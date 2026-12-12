"""Build backtest ``Dataset``s from the Parquet history store (``md bulk``) and the point-in-time
fundamentals file (``strategies fundamentals-history``)."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from datetime import UTC, date, datetime
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

import polars as pl
from sqlalchemy.engine import Engine

from retcom_market import fundamentals as fe
from retcom_market import lineage
from retcom_market.advisor.indicators import Bar
from retcom_market.fundamentals import freshness
from retcom_market.fundamentals import pit as fe_pit
from retcom_market.md import bulk
from retcom_market.strategies import factors
from retcom_market.strategies.engine import IST, Dataset
from retcom_market.strategies.universe import UniverseHistory

FUND_FILE = "fundamentals_hist.json"
INDEX_NAMES = {j[0] for j in bulk.INDEX_JOBS}


def to_bars(df: pl.DataFrame, issues: dict[str, int] | None = None) -> list[Bar]:
    """Bars from a store frame. An invalid bar is skipped (never repaired) and counted in
    ``issues["skipped_invalid"]``; a missing volume is read as 0 and counted in
    ``issues["volume_missing"]`` (md/quality.py reports both per series)."""
    out = []
    bad = no_vol = 0
    for ts, o, h, lo, c, v in df.select("ts", "open", "high", "low", "close", "volume").iter_rows():
        if None in (o, h, lo, c) or h < max(o, c, lo) or lo > min(o, c) or lo <= 0:
            bad += 1
            continue
        if v is None:
            no_vol += 1
        out.append(Bar(ts, Decimal(o), Decimal(h), Decimal(lo), Decimal(c), int(v or 0)))
    if issues is not None:
        issues["skipped_invalid"] = issues.get("skipped_invalid", 0) + bad
        issues["volume_missing"] = issues.get("volume_missing", 0) + no_vol
    return out


def load_daily(
    root: Path,
    jobs: Sequence[bulk.Job],
    start: date,
    end: date,
    issues: dict[str, dict[str, int]] | None = None,
) -> dict[str, list[Bar]]:
    out = {}
    for j in jobs:
        found: dict[str, int] = {}
        bars = to_bars(bulk.load(root, j.exchange, "ONE_DAY", j.token, start, end), found)
        if issues is not None and any(found.values()):
            issues[j.name] = found
        if bars:
            out[j.name] = bars
    return out


def universe_file(path: Path) -> list[bulk.Job]:
    """Replay a recorded universe: a backtest report (``lineage.universe.members``) or a plain
    list of ``[name, exchange, token, is_index]``. Lets a backtest rebuild the same dataset
    without the live instrument master."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    members = (
        raw.get("lineage", {}).get("universe", {}).get("members") if isinstance(raw, dict) else raw
    )
    if not isinstance(members, list) or not members:
        raise ValueError(f"{path.name}: no universe members found")
    out = []
    for m in members:
        if not (isinstance(m, list) and len(m) == 4 and all(isinstance(x, str) for x in m[:3])):
            raise ValueError(f"{path.name}: bad universe member {m!r}")
        out.append(bulk.Job(m[0], m[1], m[2], is_index=bool(m[3])))
    return out


class MinuteStore:
    """1-minute bars per (symbol, IST day), reading one Parquet year file at a time (LRU cached)."""

    def __init__(self, root: Path, tokens: dict[str, tuple[str, str]]) -> None:
        self.root, self.tokens = root, tokens
        self.files_read: dict[str, str] = {}  # relative path -> sha256 of the bytes (lineage)
        self.issues: dict[str, dict[str, int]] = {}  # per symbol: skipped / no-volume minute bars
        self._counted: set[tuple[str, date]] = set()
        self._year = lru_cache(maxsize=24)(self._load_year)

    def _load_year(self, sym: str, year: int) -> pl.DataFrame:
        ex, tok = self.tokens[sym]
        p = bulk.path_for(self.root, ex, "ONE_MINUTE", tok, year)
        if not p.exists():
            return pl.DataFrame(schema=bulk.SCHEMA)
        rel = p.relative_to(self.root).as_posix()
        if rel not in self.files_read:
            self.files_read[rel] = lineage.file_sha256(p)
        df = pl.read_parquet(p)
        return df.with_columns(
            pl.col("ts").dt.convert_time_zone("Asia/Kolkata").dt.date().alias("d")
        )

    def __call__(self, sym: str, d: date) -> list[Bar]:
        if sym not in self.tokens:
            return []
        df = self._year(sym, d.year)
        if df.is_empty():
            return []
        first = (sym, d) not in self._counted  # the same day is read many times: count once
        self._counted.add((sym, d))
        found = self.issues.setdefault(sym, {}) if first else None
        return to_bars(df.filter(pl.col("d") == d).sort("ts"), found)


FUND_SCHEMA = "fundamentals_hist.v2"
LEGACY_FUND_SCHEMA = "fundamentals_hist.v1"
LegacyZero = Literal["as_reported", "missing"]
# v1 files (before Milestone C) wrote 0 where Yahoo had no debt or interest figure, so a 0 there
# can be a real zero or a gap. "as_reported" keeps the 0 (old backtests reproduce exactly) and
# marks it "unverified"; "missing" treats it as not reported (to measure the FD-3 impact).
LEGACY_ZERO_FIELDS = ("total_debt_cr", "interest_cr")
# Live scans and replays decide now: an unverifiable 0 never earns points there. Backtests keep
# "as_reported" by default so earlier results reproduce (docs/FUNDAMENTALS.md §"Missing values").
LIVE_LEGACY_ZERO: LegacyZero = "missing"


def _legacy_row(r: dict[str, Any], policy: LegacyZero) -> dict[str, Any]:
    status = dict(r.get("field_status") or {})
    out = dict(r)
    for k in LEGACY_ZERO_FIELDS:
        v = r.get(k)
        if v is not None and Decimal(str(v)) == 0:
            if policy == "missing":
                out[k] = None
                status[k] = "missing"
            else:
                status[k] = "unverified"
    out["field_status"] = status
    return out


def load_fundamentals(
    path: Path, legacy_zero: LegacyZero = "as_reported"
) -> dict[str, list[dict[str, Any]]]:
    """``{symbol: [row, ...]}`` with ``filed_on`` as a date (rows from ``history_rows``)."""
    if not path.exists():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    legacy = raw.get("schema_version", LEGACY_FUND_SCHEMA) == LEGACY_FUND_SCHEMA
    out: dict[str, list[dict[str, Any]]] = {}
    for sym, rows in raw.get("rows", {}).items():
        out[sym] = [
            {
                **(_legacy_row(r, legacy_zero) if legacy else r),
                "filed_on": date.fromisoformat(r["filed_on"]),
            }
            for r in rows
        ]
    return out


def archive_fundamentals(path: Path) -> Path | None:
    """Keep the current file as ``<stem>.<sha12>.json`` before it is replaced (never deleted)."""
    if not path.exists():
        return None
    blob = path.read_bytes()
    dest = path.with_name(f"{path.stem}.{hashlib.sha256(blob).hexdigest()[:12]}.json")
    if not dest.exists():
        dest.write_bytes(blob)
    return dest


def audit_fundamentals(path: Path, today: date) -> dict[str, Any]:
    """Read-only FD-3 impact report on one history file: rows whose debt or interest is 0 in a
    v1 file (real zero or gap: cannot tell without a re-fetch), the factor_v1 score of each
    under both legacy policies (valuation depends on the day's price, so the total is a range),
    rows dated after ``today`` and rows whose filing date is probably a later quarter."""
    ident = fundamentals_identity(path)
    kept = load_fundamentals(path, "as_reported")
    gaps = load_fundamentals(path, "missing")
    unit = 100 // fe.profile("factor_v1").max_points  # points of total per pillar point
    affected: list[dict[str, Any]] = []
    for sym, rows in kept.items():
        latest = fe.as_of(rows, today)
        for row, alt in zip(rows, gaps[sym], strict=True):
            marked = sorted(k for k, v in row["field_status"].items() if v == "unverified")
            if not marked:
                continue
            a, b = (fe.score(r, "factor_v1", price=Decimal(1)) for r in (row, alt))
            base_a = sum(v for k, v in a.pillars.items() if k != "valuation")
            base_b = sum(v for k, v in b.pillars.items() if k != "valuation")
            affected.append(
                {
                    "symbol": sym,
                    "period_end": row["period_end"],
                    "filed_on": row["filed_on"].isoformat(),
                    "fields": marked,
                    "values": {k: row[k] for k in LEGACY_ZERO_FIELDS},
                    "current_row": latest is row,
                    "score_as_reported": [base_a * unit, (base_a + 4) * unit],
                    "score_if_missing": [base_b * unit, (base_b + 4) * unit],
                    "blocking_if_missing": factors.red_flags(alt),
                }
            )
    future = [
        {"symbol": s, "period_end": r["period_end"], "filed_on": r["filed_on"].isoformat()}
        for s, rows in kept.items()
        for r in rows
        if r["filed_on"] > today
    ]
    return {
        "file": ident,
        "rows": sum(len(r) for r in kept.values()),
        "affected": affected,
        "affected_symbols": sorted({x["symbol"] for x in affected}),
        "filed_after_today": future,
    }


def freshness_audit(path: Path, today: date) -> dict[str, Any]:
    """Read-only: what the *proposed* per-category freshness policy (fundamentals/freshness.py)
    would do on each 1 Jan / 1 Jul since the first filing, next to the single 550-day cut-off
    proposed in Milestone C, plus how each row's filing date was found (point-in-time status)."""
    rows = load_fundamentals(path, "as_reported")
    pol = freshness.policy()
    filed = [r["filed_on"] for rs in rows.values() for r in rs]
    if not filed:
        return {"policy": pol.version, "dates": []}
    dates = [
        date(y, m, 1)
        for y in range(min(filed).year, today.year + 1)
        for m in (1, 7)
        if min(filed) <= date(y, m, 1) <= today
    ]
    out = []
    for d in dates:
        latest = {s: fe.as_of(rs, d) for s, rs in rows.items()}
        have = {s: r for s, r in latest.items() if r is not None}
        stale: dict[str, list[str]] = {}
        for s, r in have.items():
            for cat, st in freshness.assess(r, d, pol).items():
                if st == "stale":
                    stale.setdefault(cat, []).append(s)
        old_cut = [
            s for s, r in have.items() if fe_pit.age_days(r, d) > fe_pit.PROPOSED_MAX_AGE_DAYS
        ]
        out.append(
            {
                "date": d.isoformat(),
                "symbols_with_row": len(have),
                "stale_by_category": {k: len(v) for k, v in sorted(stale.items())},
                "stale_annual_symbols": sorted(stale.get("annual_statements", [])),
                "dropped_by_550_day_cutoff": len(old_cut),
            }
        )
    all_rows = [r for rs in rows.values() for r in rs]
    lag = sum(
        1 for r in all_rows if (r["filed_on"] - date.fromisoformat(r["period_end"])).days == 61
    )
    basis = {
        k: sum(1 for r in all_rows if freshness.pit_status(r) == k)
        for k in sorted({freshness.pit_status(r) for r in all_rows})
    }
    return {
        "policy": pol.version,
        "policy_status": pol.status,
        "policy_hash": pol.hash,
        "dates": out,
        "point_in_time": {
            "rows": len(all_rows),
            "verified_rows": 0,
            "basis_recorded": basis,
            "inferred_lag_rule_rows": lag,
            "inferred_vendor_date_rows": len(all_rows) - lag,
            "note": "no row has an exchange filing timestamp; Yahoo values are restated, not "
            "as first filed: the dataset is NOT point-in-time verified",
        },
    }


def fundamentals_identity(path: Path, legacy_zero: LegacyZero = "as_reported") -> dict[str, Any]:
    """What a backtest read: file hash, schema, fetch time and the legacy-zero policy."""
    if not path.exists():
        return {"file": path.name, "present": False}
    blob = path.read_bytes()
    raw = json.loads(blob)
    schema = raw.get("schema_version", LEGACY_FUND_SCHEMA)
    return {
        "file": path.name,
        "present": True,
        "sha256": "sha256:" + hashlib.sha256(blob).hexdigest()[:16],
        "schema_version": schema,
        "fetched_at": raw.get("fetched_at"),
        "legacy_zero": legacy_zero if schema == LEGACY_FUND_SCHEMA else None,
        "symbols": len(raw.get("rows", {})),
    }


def warm_start(start: date) -> date:
    """First day loaded: ~2 years before ``start`` so 200-day / 12-month indicators are ready."""
    return date(start.year - 2, start.month, 1)


def build(
    engine: Engine | None,
    data_dir: Path,
    start: date,
    end: date,
    with_minute: bool = False,
    fundamentals_mode: str = "require",
    lots: dict[str, int] | None = None,
    legacy_zero: LegacyZero = "as_reported",
    fundamentals_max_age_days: int | None = None,
    jobs: Sequence[bulk.Job] | None = None,
    history: UniverseHistory | None = None,
    bars_root: Path | None = None,
) -> Dataset:
    """``jobs``: a recorded universe (``universe_file``); ``history``: a point-in-time universe
    (strategies/universe.py: every instrument that was ever a member is loaded, the engine
    offers only members per day) plus any index ``jobs``; default: today's instrument master
    (survivorship-biased for past years: docs/BACKTEST_BIAS_AUDIT.md). ``bars_root``: read
    bars from a dataset checkout (md/registry.py) instead of ``data_dir / "hist"``."""
    root = bars_root or data_dir / "hist"
    source = "file" if jobs is not None else "instrument_master"
    if history is not None:
        idx_jobs = [j for j in (jobs or bulk.universe_indices()) if j.is_index]
        names = {j.name for j in history.instruments()}
        jobs = history.instruments() + [j for j in idx_jobs if j.name not in names]
        source = "universe_history"
    elif jobs is not None:
        jobs = list(jobs)
    elif engine is not None:
        jobs = bulk.universe(engine)
    else:
        raise ValueError("build: give a database engine or a recorded universe (jobs)")
    idx = [j for j in jobs if j.is_index]
    stk = [j for j in jobs if not j.is_index]
    warm = warm_start(start)
    tokens = {j.name: (j.exchange, j.token) for j in jobs}
    issues: dict[str, dict[str, int]] = {}
    return Dataset(
        daily=load_daily(root, stk, warm, end, issues),
        index=load_daily(root, idx, warm, end, issues),
        minute=MinuteStore(root, tokens) if with_minute else (lambda _s, _d: ()),
        fundamentals=load_fundamentals(data_dir / FUND_FILE, legacy_zero),
        lots=lots or {},
        fundamentals_mode="ignore" if fundamentals_mode == "ignore" else "require",
        fundamentals_meta=fundamentals_identity(data_dir / FUND_FILE, legacy_zero),
        fundamentals_max_age_days=fundamentals_max_age_days,
        universe=[(j.name, j.exchange, j.token, j.is_index) for j in sorted(jobs)],
        universe_source=source,
        load_issues=issues,
        membership=history,
    )


def coverage(data: Dataset) -> dict[str, Any]:
    """What the dataset actually holds — shown in every report (honest limits)."""

    def span(series: dict[str, list[Bar]] | Any) -> list[str] | None:
        firsts = [s[0].ts for s in series.values() if s]
        lasts = [s[-1].ts for s in series.values() if s]
        if not firsts:
            return None
        return [
            min(firsts).astimezone(IST).date().isoformat(),
            max(lasts).astimezone(IST).date().isoformat(),
        ]

    filed = [r["filed_on"] for rows in data.fundamentals.values() for r in rows]
    return {
        "stocks": len(data.daily),
        "indices": sorted(data.index),
        "daily_span": span(data.daily),
        "fundamentals_symbols": len(data.fundamentals),
        "fundamentals_from": min(filed).isoformat() if filed else None,
        "fundamentals_mode": data.fundamentals_mode,
        "fundamentals_dataset": dict(data.fundamentals_meta),
        "fundamentals_max_age_days": data.fundamentals_max_age_days,
        "news_mode": data.news_mode,
        "built_at": datetime.now(UTC).isoformat(),
    }

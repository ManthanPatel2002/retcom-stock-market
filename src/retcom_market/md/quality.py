"""Bar data-quality checks (Milestone D). Read-only: suspicious bars are counted and listed with a
status, never deleted, fixed or filled. Rules follow knowledge/23-financial-data/data-engineering.md
§2 (OHLC sanity, missing, duplicates, stale, corporate-action jumps, freshness, outliers).

A flagged bar is not automatically wrong. ``invalid`` means it breaks a hard rule (high below the
body, a price ≤ 0, negative volume, a future timestamp); ``suspicious`` means it may be a genuine
market event (a crash, a special session, a suspension) or a data problem, and needs review.

Ratios used to *flag* price jumps are computed in float: this is a screening heuristic, never a
money calculation, and no stored value is derived from it.
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Literal

import polars as pl

from retcom_market.md import bulk

QUALITY_VERSION = "bar-quality.v1"
IST = "Asia/Kolkata"
Status = Literal["ok", "warn", "fail"]
SESSION_OPEN_MIN, SESSION_CLOSE_MIN = 9 * 60 + 15, 15 * 60 + 30  # IST minutes, continuous session
FULL_SESSION_BARS = SESSION_CLOSE_MIN - SESSION_OPEN_MIN  # 375 one-minute bars
JUMP_PCT = 20.0  # |close/prev close - 1| above this is reviewed [Strategy]
# Price ratios a split, bonus or consolidation produces (new/old). A back-adjusted series should
# not show them; if it does, the history may be unadjusted around that date (FYERS-COMPAT §4).
# 3/4 and 4/5 (bonus 1:3, 1:4) are left out: crash days (2008-01-21, 2020-03-23) land there.
CA_RATIOS = (1 / 2, 1 / 3, 2 / 3, 1 / 4, 1 / 5, 1 / 10, 2.0, 5.0, 10.0)
CA_TOLERANCE = 0.03
LIMITATIONS = (
    "calendar: proxy = sessions with a NIFTY daily bar, not an exchange holiday table",
    "adjustment: vendor back-adjusted as of each download; the download date of a bar is not "
    "stored, so a series downloaded at different times can be partly adjusted",
    "identity: exchange + token only; symbol, ISIN and renames need the instrument master",
)


@dataclass
class SeriesReport:
    exchange: str
    token: str
    interval: str
    name: str | None
    is_index: bool
    files: int
    rows: int
    first_ts: str | None
    last_ts: str | None
    expected_interval: str
    observed_interval_s: int | None
    expected_sessions: int
    missing_sessions: int
    extra_sessions: int
    coverage_pct: float | None
    duplicates: int
    out_of_order: int
    misfiled_rows: int
    invalid_ohlc: int
    non_positive_price: int
    negative_volume: int
    null_values: int
    future_ts: int
    zero_volume: int
    off_session: int
    weekend_sessions: int
    stale_repeats: int
    intraday_gaps: int
    short_sessions: int
    suspected_corporate_actions: list[dict[str, Any]] = field(default_factory=list)
    large_moves: list[dict[str, Any]] = field(default_factory=list)
    suspected_corporate_action_count: int = 0
    large_move_count: int = 0
    status: Status = "ok"
    reasons: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


# One definition of a bad bar, used by the audit and by the validated derived dataset
# (md/registry.py). A bar is invalid when its high/low do not bound open and close, a price is
# not positive, the volume is negative, or a value is missing.
INVALID_OHLC = (
    (pl.col("high") < pl.max_horizontal("open", "close"))
    | (pl.col("low") > pl.min_horizontal("open", "close"))
    | (pl.col("high") < pl.col("low"))
)
NON_POSITIVE = (
    (pl.col("open") <= 0) | (pl.col("high") <= 0) | (pl.col("low") <= 0) | (pl.col("close") <= 0)
)
BAD_BAR = (
    INVALID_OHLC | NON_POSITIVE | (pl.col("volume") < 0) | pl.any_horizontal(pl.all().is_null())
).fill_null(True)


def calendar_from(daily: pl.DataFrame) -> list[date]:
    """Proxy trading calendar: the IST dates that have a bar in ``daily`` (NIFTY by default)."""
    if daily.is_empty():
        return []
    return sorted(set(daily["ts"].dt.convert_time_zone(IST).dt.date().to_list()))


def _read(paths: Sequence[Path]) -> tuple[pl.DataFrame, int]:
    """All year files in file order (no sort, no de-duplication: those are checked) and the
    number of rows stored in a year file that does not match their UTC year."""
    frames, misfiled = [], 0
    for p in paths:
        df = pl.read_parquet(p)
        misfiled += int((df["ts"].dt.year() != int(p.stem)).sum())
        frames.append(df)
    if not frames:
        return pl.DataFrame(schema=bulk.SCHEMA), 0
    return pl.concat(frames), misfiled


def classify_jumps(
    sessions: Sequence[date], closes: Sequence[float | None]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Close-to-close moves above ``JUMP_PCT``: (suspected corporate actions, large moves)."""
    cas: list[dict[str, Any]] = []
    moves: list[dict[str, Any]] = []
    for i in range(1, len(closes)):
        a, b = closes[i - 1], closes[i]
        if a is None or b is None or a <= 0:
            continue
        r = b / a
        if abs(r - 1) * 100 <= JUMP_PCT:
            continue
        near = _nearest_ratio(r)
        item = {"session": sessions[i].isoformat(), "ratio": round(r, 4)}
        if near is not None:
            cas.append({**item, "nearest_ca_ratio": round(near, 4)})
        else:
            moves.append({**item, "change_pct": round((r - 1) * 100, 2)})
    return cas, moves


def _nearest_ratio(r: float) -> float | None:
    best = min(CA_RATIOS, key=lambda x: abs(r / x - 1))
    return best if abs(r / best - 1) <= CA_TOLERANCE else None


def check_series(
    df: pl.DataFrame,
    *,
    exchange: str,
    token: str,
    interval: str,
    calendar: Sequence[date],
    now: datetime,
    is_index: bool = False,
    name: str | None = None,
    files: int = 0,
    misfiled: int = 0,
    max_listed: int = 20,
) -> SeriesReport:
    """Check one series. ``df`` is in stored order; ``calendar`` is the proxy session list."""
    daily = interval == "ONE_DAY"
    rows = df.height
    dup = int(df["ts"].is_duplicated().sum()) if rows else 0
    ooo = int((df["ts"].diff().dt.total_microseconds() < 0).sum()) if rows > 1 else 0
    nulls = int(sum(df[c].null_count() for c in df.columns)) if rows else 0
    s = df.unique(subset="ts", keep="last").sort("ts").drop_nulls() if rows else df
    o, h, lo, c, v = (s[k] for k in ("open", "high", "low", "close", "volume"))
    invalid = int(s.select(INVALID_OHLC.sum()).item()) if s.height else 0
    nonpos = int(s.select(NON_POSITIVE.sum()).item()) if s.height else 0
    negvol = int((v < 0).sum()) if s.height else 0
    future = int((s["ts"] > now.astimezone(UTC)).sum()) if s.height else 0
    zero_vol = 0 if is_index else int((v == 0).sum()) if s.height else 0
    local = s["ts"].dt.convert_time_zone(IST)
    minutes = local.dt.hour().cast(pl.Int32) * 60 + local.dt.minute().cast(pl.Int32)
    if daily:
        off = int((minutes != 0).sum())  # daily bars are stamped at IST midnight
    else:
        off = int(((minutes < SESSION_OPEN_MIN) | (minutes >= SESSION_CLOSE_MIN)).sum())
    sessions = local.dt.date()
    present = sorted(set(sessions.to_list()))
    weekend = sum(1 for d in present if d.weekday() >= 5)
    cal = [d for d in calendar if present and present[0] <= d <= present[-1]]
    cal_set, present_set = set(cal), set(present)
    missing = len(cal_set - present_set)
    extra = len(present_set - cal_set) if cal else 0
    stale = gaps = short = 0
    observed: int | None = None
    cas: list[dict[str, Any]] = []
    moves: list[dict[str, Any]] = []
    if s.height > 1:
        diffs = s["ts"].diff().dt.total_seconds().drop_nulls()
        observed = int(diffs.mode().sort()[0]) if diffs.len() else None
    if daily and s.height > 1:
        same = (
            (o == o.shift(1))
            & (h == h.shift(1))
            & (lo == lo.shift(1))
            & (c == c.shift(1))
            & (v == v.shift(1))
        )
        stale = 0 if is_index else int(same.fill_null(False).sum())
        cas, moves = classify_jumps(sessions.to_list(), c.cast(pl.Float64).to_list())
    if not daily and s.height > 1:
        inside = (minutes >= SESSION_OPEN_MIN) & (minutes < SESSION_CLOSE_MIN)
        g = (
            s.with_columns(d=sessions)
            .filter(inside)
            .group_by("d")
            .agg(n=pl.len(), gap=(pl.col("ts").diff().dt.total_seconds() > 60).sum())
        )
        gaps = int(g["gap"].sum())
        short = int((g["n"] < FULL_SESSION_BARS).sum())
    expected = len(cal)
    coverage = round(100 * (expected - missing) / expected, 2) if expected else None
    rep = SeriesReport(
        exchange=exchange,
        token=token,
        interval=interval,
        name=name,
        is_index=is_index,
        files=files,
        rows=rows,
        first_ts=s["ts"][0].isoformat() if s.height else None,
        last_ts=s["ts"][-1].isoformat() if s.height else None,
        expected_interval="1 session" if daily else "60s within 09:15-15:30 IST",
        observed_interval_s=observed,
        expected_sessions=expected,
        missing_sessions=missing,
        extra_sessions=extra,
        coverage_pct=coverage,
        duplicates=dup,
        out_of_order=ooo,
        misfiled_rows=misfiled,
        invalid_ohlc=invalid,
        non_positive_price=nonpos,
        negative_volume=negvol,
        null_values=nulls,
        future_ts=future,
        zero_volume=zero_vol,
        off_session=off,
        weekend_sessions=weekend,
        stale_repeats=stale,
        intraday_gaps=gaps,
        short_sessions=short,
        suspected_corporate_actions=cas[:max_listed],
        large_moves=moves[:max_listed],
        suspected_corporate_action_count=len(cas),
        large_move_count=len(moves),
    )
    _grade(rep)
    return rep


def _grade(r: SeriesReport) -> None:
    hard = {
        "duplicates": r.duplicates,
        "out_of_order": r.out_of_order,
        "misfiled_rows": r.misfiled_rows,
        "invalid_ohlc": r.invalid_ohlc,
        "non_positive_price": r.non_positive_price,
        "negative_volume": r.negative_volume,
        "null_values": r.null_values,
        "future_ts": r.future_ts,
    }
    soft = {
        "missing_sessions": r.missing_sessions,
        "extra_sessions": r.extra_sessions,
        "off_session": r.off_session,
        "weekend_sessions": r.weekend_sessions,
        "zero_volume": r.zero_volume,
        "stale_repeats": r.stale_repeats,
        "intraday_gaps": r.intraday_gaps,
        "short_sessions": r.short_sessions,
        "suspected_corporate_actions": r.suspected_corporate_action_count,
        "large_moves": r.large_move_count,
    }
    r.reasons = [f"{k}={v}" for k, v in hard.items() if v] + [
        f"{k}={v}" for k, v in soft.items() if v
    ]
    if r.rows == 0:
        r.status, r.reasons = "fail", ["no rows"]
    elif any(hard.values()):
        r.status = "fail"
    elif any(soft.values()):
        r.status = "warn"


def series_paths(root: Path, exchange: str, interval: str, token: str) -> list[Path]:
    d = root / exchange / interval / token
    return sorted(d.glob("*.parquet"), key=lambda p: p.stem) if d.is_dir() else []


def file_digest(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def audit(
    root: Path,
    now: datetime,
    intervals: Sequence[str] = ("ONE_DAY",),
    calendar_token: tuple[str, str] = ("NSE", "99926000"),
    tokens: Sequence[tuple[str, str]] | None = None,
) -> dict[str, Any]:
    """Per-series quality report over the Parquet store at ``root`` (read-only). The report
    carries the sha256 of every file it read, so it is tied to that exact data."""
    names = {(ex, tok): n for n, ex, tok in bulk.INDEX_JOBS}
    cal_paths = series_paths(root, calendar_token[0], "ONE_DAY", calendar_token[1])
    cal = calendar_from(_read(cal_paths)[0])
    series: list[dict[str, Any]] = []
    digests: dict[str, str] = {}
    for interval in intervals:
        found = sorted(
            {(p.parent.parent.name, p.name) for p in root.glob(f"*/{interval}/*") if p.is_dir()}
        )
        for ex, tok in found:
            if tokens is not None and (ex, tok) not in tokens:
                continue
            paths = series_paths(root, ex, interval, tok)
            for p in paths:
                digests[str(p.relative_to(root).as_posix())] = file_digest(p)
            df, misfiled = _read(paths)
            rep = check_series(
                df,
                exchange=ex,
                token=tok,
                interval=interval,
                calendar=cal,
                now=now,
                is_index=(ex, tok) in names,
                name=names.get((ex, tok)),
                files=len(paths),
                misfiled=misfiled,
            )
            series.append(rep.as_dict())
    listing = "".join(f"{k}\t{v}\n" for k, v in sorted(digests.items()))
    by_status = {s: sum(1 for r in series if r["status"] == s) for s in ("ok", "warn", "fail")}
    return {
        "report_version": "data-quality.v1",
        "quality_version": QUALITY_VERSION,
        "generated_at": now.astimezone(UTC).isoformat(),
        "root": root.name,
        "intervals": list(intervals),
        "calendar": {
            "source": f"proxy:{calendar_token[0]}/{calendar_token[1]} daily bars",
            "sessions": len(cal),
            "first": cal[0].isoformat() if cal else None,
            "last": cal[-1].isoformat() if cal else None,
            "sha256": hashlib.sha256("\n".join(d.isoformat() for d in cal).encode()).hexdigest(),
        },
        "files": len(digests),
        "files_sha256": hashlib.sha256(listing.encode()).hexdigest(),
        "source": {
            "vendor": "Angel One SmartAPI getCandleData (account holder's own use)",
            "adjustment": "vendor back-adjusted as of download (probed once: RELIANCE 2024 bonus)",
        },
        "limitations": list(LIMITATIONS),
        "summary": {
            "series": len(series),
            **by_status,
            "rows": sum(r["rows"] for r in series),
            "missing_sessions": sum(r["missing_sessions"] for r in series),
            "duplicates": sum(r["duplicates"] for r in series),
            "invalid_bars": sum(
                r["invalid_ohlc"] + r["non_positive_price"] + r["negative_volume"] for r in series
            ),
            "suspected_corporate_actions": sum(
                r["suspected_corporate_action_count"] for r in series
            ),
            "large_moves": sum(r["large_move_count"] for r in series),
        },
        "series": series,
    }

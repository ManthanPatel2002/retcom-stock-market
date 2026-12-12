"""Price adjustment status of bar series and corporate-action reconciliation (Milestone E).

Knowledge: 19-events/corporate-action-adjustments.md (price factors: bonus a:b -> b/(a+b), split
FV x -> y: y/x; raw history shows fake jumps on ex-dates), 23-financial-data/data-engineering.md
§4 (adjustment drift) and §5 (vintages).

The store's bars come from the vendor "as of each download" and no adjustment flag is stored, so
every series starts as ``unknown``. A status other than ``unknown`` is only given from evidence:

- ``reconcile``: for every split or bonus with a price factor, compare the close-to-close move on
  the ex-date with the factor. A move that matches the factor means the series is *raw* at that
  action; no move means it is *adjusted* at that action. Mixed answers mean *partly adjusted*.
  Unexplained ratio jumps (``quality.classify_jumps``) are listed separately.
- ``compare_vintages``: two downloads of the same instrument (for example the store and the
  advisor's bar cache). A constant close ratio other than 1 over part of the overlap means the
  vendor re-adjusted history between the downloads; ratio 1 everywhere means they agree. A
  mismatch on most days means the two tokens are not the same instrument.

Nothing here changes a bar. Ratios are floats on purpose: this is a heuristic, never money.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from enum import StrEnum
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import polars as pl

from retcom_market import lineage as lin
from retcom_market.md import bulk
from retcom_market.md.quality import IST, classify_jumps

ADJUSTMENT_VERSION = "adjustment-status.v1"
FACTOR_TOL = 0.03  # |observed / factor - 1| within 3% -> the jump is the corporate action
NO_MOVE_TOL = 0.05  # |observed - 1| within 5% -> no corporate-action jump on the ex-date
PRICE_KINDS = frozenset({"bonus", "split"})


class AdjustmentStatus(StrEnum):
    RAW = "raw"  # not adjusted at any tested action
    SPLIT_ADJUSTED = "split_adjusted"  # adjusted at every tested split/bonus
    SPLIT_DIVIDEND_ADJUSTED = "split_and_dividend_adjusted"
    TOTAL_RETURN = "total_return"
    VENDOR_ADJUSTED = "vendor_adjusted"  # the vendor documents an adjustment we did not test
    PARTLY_ADJUSTED = "partly_adjusted"  # adjusted at some actions, raw at others
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class CorporateAction:
    symbol: str
    ex_date: date
    kind: str
    price_factor: Decimal | None
    source: str
    source_ref: str


def actions_from_rows(rows: Sequence[Mapping[str, Any]]) -> list[CorporateAction]:
    """Rows from ``hist.importers.corp_action_rows`` (NSE export) -> actions."""
    return [
        CorporateAction(
            symbol=str(r["symbol"]),
            ex_date=r["ex_date"],
            kind=str(r["kind"]),
            price_factor=r.get("price_factor"),
            source=str(r["source"]),
            source_ref=str(r["source_ref"]),
        )
        for r in rows
    ]


def _move_on(closes: Mapping[date, float], days: Sequence[date], d: date) -> float | None:
    """Close on the first session on/after ``d`` over the close of the session before it."""
    after = [x for x in days if x >= d]
    if not after:
        return None
    i = days.index(after[0])
    if i == 0 or (after[0] - d).days > 4:  # before the series, or inside a data gap
        return None
    prev, cur = closes[days[i - 1]], closes[days[i]]
    return cur / prev if prev > 0 else None


def reconcile(
    symbol: str, closes: Mapping[date, float], actions: Sequence[CorporateAction]
) -> dict[str, Any]:
    """Status of one series at its corporate actions (``closes`` by IST session date)."""
    days = sorted(closes)
    tested: list[dict[str, Any]] = []
    for a in sorted(actions, key=lambda x: x.ex_date):
        if a.symbol != symbol:
            continue
        item: dict[str, Any] = {"ex_date": a.ex_date.isoformat(), "kind": a.kind}
        if a.kind not in PRICE_KINDS or not a.price_factor:
            tested.append({**item, "result": "not_used"})  # dividends, rights, buybacks
            continue
        f = float(a.price_factor)
        r = _move_on(closes, days, a.ex_date)
        item |= {"factor": round(f, 6), "observed": None if r is None else round(r, 4)}
        if r is None:
            res = "no_data"
        elif abs(r / f - 1) <= FACTOR_TOL:
            res = "raw_at_action"
        elif abs(r - 1) <= NO_MOVE_TOL:
            res = "adjusted_at_action"
        else:
            res = "inconclusive"
        tested.append({**item, "result": res})
    action_days = {a.ex_date for a in actions if a.symbol == symbol and a.kind in PRICE_KINDS}
    suspects, _ = classify_jumps(days, [closes[d] for d in days])
    unexplained = [
        s
        for s in suspects
        if not any(abs((date.fromisoformat(s["session"]) - x).days) <= 4 for x in action_days)
    ]
    raw = sum(1 for t in tested if t["result"] == "raw_at_action")
    adj = sum(1 for t in tested if t["result"] == "adjusted_at_action")
    if raw and adj:
        status = AdjustmentStatus.PARTLY_ADJUSTED
    elif raw:
        status = AdjustmentStatus.RAW
    elif adj and not unexplained:
        status = AdjustmentStatus.SPLIT_ADJUSTED
    else:
        status = AdjustmentStatus.UNKNOWN
    return {
        "symbol": symbol,
        "status": status.value,
        "scope": (
            f"{raw + adj} split/bonus action(s) tested; whether the action list is complete "
            "is not verified"
            if raw + adj
            else "no testable split/bonus action in the supplied records"
        ),
        "actions": tested,
        "unexplained_jumps": unexplained,
    }


def compare_vintages(
    a: Mapping[date, float], b: Mapping[date, float], ndigits: int = 4
) -> dict[str, Any]:
    """Two downloads of one instrument: overlap, equal days and constant-ratio segments."""
    days = sorted(set(a) & set(b))
    segs: list[dict[str, Any]] = []
    for d in days:
        if b[d] <= 0:
            continue
        r = round(a[d] / b[d], ndigits)
        if segs and segs[-1]["ratio"] == r:
            segs[-1]["to"], segs[-1]["days"] = d.isoformat(), segs[-1]["days"] + 1
        else:
            segs.append({"from": d.isoformat(), "to": d.isoformat(), "days": 1, "ratio": r})
    equal = sum(s["days"] for s in segs if s["ratio"] == 1.0)
    other = [s for s in segs if s["ratio"] != 1.0]
    if not days:
        verdict = "no_overlap"
    elif equal == len(days):
        verdict = "identical"
    elif equal < 0.5 * len(days):
        verdict = "different_instrument_or_basis"
    elif sum(s["days"] for s in other) <= 3:
        verdict = "differs_on_few_days"  # e.g. a bar stored before the session closed
    elif len(other) <= 2 and all(s["days"] >= 5 for s in other):
        verdict = "re_adjusted_between_downloads"  # a constant factor on a block of days
    else:
        verdict = "inconsistent"
    return {
        "overlap_days": len(days),
        "equal_days": equal,
        "differing_days": [s["from"] for s in other if s["days"] == 1][:10],
        "segments": segs[:10],
        "verdict": verdict,
    }


def store_closes(store: Path, exchange: str, token: str) -> dict[date, float]:
    """Daily closes by IST session date (bars are stamped at IST midnight)."""
    df = bulk.load(store, exchange, "ONE_DAY", token, date(1990, 1, 1), date(2100, 1, 1))
    if df.is_empty():
        return {}
    d = df.select(pl.col("ts").dt.convert_time_zone(IST).dt.date(), pl.col("close"))
    return {k: float(v) for k, v in zip(d["ts"].to_list(), d["close"].to_list(), strict=True)}


def cache_series(path: Path) -> dict[str, tuple[str, str, dict[date, float]]]:
    """The advisor bar cache (``data/advisor/cache/universe.json``): symbol -> (exchange,
    token, closes by IST date). A separate, later download of the same vendor's bars."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    out: dict[str, tuple[str, str, dict[date, float]]] = {}
    for sym, item in (raw.get("data") or {}).items():
        parts = str(item.get("ticker", "")).split(":")
        if len(parts) != 3 or not parts[2].isdigit():
            continue
        closes: dict[date, float] = {}
        for b in item.get("bars") or []:
            t = datetime.fromisoformat(str(b[0])).astimezone(UTC)
            closes[t.astimezone(ZoneInfo("Asia/Kolkata")).date()] = float(Decimal(str(b[4])))
        out[str(sym)] = (parts[1], parts[2], closes)
    return out


def report(
    store: Path,
    *,
    now: datetime,
    cache: Path | None = None,
    actions: Sequence[CorporateAction] = (),
) -> dict[str, Any]:
    """Read-only adjustment report: status per named series (from the cache's symbol map) and a
    vintage / instrument-mapping check against the cache."""
    have_cache = cache is not None and cache.exists()
    named = cache_series(cache) if cache is not None and have_cache else {}
    cache_ref = (
        {"path": str(cache), "sha256": lin.file_sha256(cache)}
        if cache is not None and have_cache
        else None
    )
    series = []
    for sym, (ex, token, other) in sorted(named.items()):
        mine = store_closes(store, ex, token)
        rec = reconcile(sym, mine, actions)
        vint = compare_vintages(mine, other) if mine else {"verdict": "not_in_store"}
        series.append({"exchange": ex, "token": token, **rec, "vintage_check": vint})
    counts: dict[str, int] = {}
    for s in series:
        counts[s["vintage_check"]["verdict"]] = counts.get(s["vintage_check"]["verdict"], 0) + 1
    status: dict[str, int] = {}
    for s in series:
        status[s["status"]] = status.get(s["status"], 0) + 1
    return {
        "report_version": ADJUSTMENT_VERSION,
        "generated_at": lin.ts(now),
        "store": str(store),
        "cache": cache_ref,
        "actions": {"count": len(actions), "sources": sorted({a.source_ref for a in actions})},
        "summary": {"series": len(series), "status": status, "vintage_check": counts},
        "series": series,
        "limitations": [
            "status stays 'unknown' without corporate-action records (none are stored locally)",
            "the vintage check covers only the symbols in the advisor cache and its date range",
            "a matching vintage proves the two downloads agree, not that either is adjusted",
        ],
    }

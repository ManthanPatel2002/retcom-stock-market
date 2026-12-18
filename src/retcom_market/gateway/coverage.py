"""Coverage refresh and report: what history we really hold, per symbol and category.

Sources counted (read-only aggregates):
- ``bars_1d``: ``hist.candles_1d`` per security; expected sessions = ``hist.calendar`` NSE_EQ days
  in [first, last] (the calendar is itself a proxy: sessions with a NIFTY bar, md/quality.py).
- ``fundamentals``: annual rows per symbol in ``fundamentals_hist.json``.
- ``option_chain``: recorded snapshots per underlying in ``md.chain_snapshots``.

Status thresholds are [Strategy] defaults (prompt §4 asks for 5 years where free data allows):
``ok`` = at least ``TARGET_YEARS`` years, gaps ≤ ``MAX_GAP_SHARE`` of expected sessions and fresh;
``stale`` = last bar older than ``STALE_DAYS`` before the newest bar in the store; ``missing`` = no
rows; else ``partial``. Nothing is estimated: unknown values stay None.
"""

from __future__ import annotations

import bisect
from collections import Counter
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from statistics import median
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from retcom_market.hist import db as hdb
from retcom_market.md import db as mdb

IST = ZoneInfo("Asia/Kolkata")
TARGET_YEARS = 5
MAX_GAP_SHARE = 0.02
STALE_DAYS = 7
SEGMENT = "NSE_EQ"


def _years(first: date | None, last: date | None) -> Decimal | None:
    if first is None or last is None:
        return None
    return Decimal(str(round((last - first).days / 365.25, 2)))


def classify(
    rows: int,
    years: Decimal | None,
    gaps: int | None,
    expected: int | None,
    last: date | None,
    newest: date | None,
) -> str:
    if rows == 0 or last is None:
        return "missing"
    if newest is not None and (newest - last).days > STALE_DAYS:
        return "stale"
    enough = years is not None and years >= TARGET_YEARS
    tight = gaps is not None and expected and gaps <= MAX_GAP_SHARE * expected
    return "ok" if enough and tight else "partial"


def _bars_1d(s: Session, now: datetime) -> list[dict[str, Any]]:
    c, sec = hdb.Candle1d, hdb.Security
    days = sorted(
        s.scalars(select(hdb.TradingDay.day).where(hdb.TradingDay.segment == SEGMENT)).all()
    )
    agg = s.execute(
        select(
            c.security_id,
            func.min(c.ts).label("first"),
            func.max(c.ts).label("last"),
            func.count().label("n"),
        ).group_by(c.security_id)
    ).all()
    by_id = {r.security_id: r for r in agg}
    newest = max((r.last for r in agg), default=None)
    newest_d = newest.astimezone(IST).date() if newest else None
    # One row per symbol: a symbol can hold several security rows (new token, series change),
    # so merge their bars; one row per security would repeat the upsert key.
    merged: dict[str, tuple[datetime | None, datetime | None, int]] = {}
    for x in s.scalars(select(sec).where(sec.exchange == "NSE", sec.kind == "EQ")).all():
        r = by_id.get(x.security_id)
        f0, l0, n0 = merged.get(x.symbol, (None, None, 0))
        if r is not None:
            f0 = r.first if f0 is None else min(f0, r.first)
            l0 = r.last if l0 is None else max(l0, r.last)
            n0 += int(r.n)
        merged[x.symbol] = (f0, l0, n0)
    out = []
    for symbol, (f, la, n) in sorted(merged.items()):
        first = f.astimezone(IST).date() if f else None
        last = la.astimezone(IST).date() if la else None
        expected = gaps = None
        if first and last and days:
            expected = bisect.bisect_right(days, last) - bisect.bisect_left(days, first)
            gaps = max(0, expected - n) if expected else None
        yrs = _years(first, last)
        out.append(
            {
                "symbol": symbol,
                "category": "bars_1d",
                "source": "hist.candles_1d",
                "exchange": "NSE",
                "first_date": first,
                "last_date": last,
                "rows": n,
                "expected": expected or None,
                "gaps": gaps,
                "years": yrs,
                "status": classify(n, yrs, gaps, expected, last, newest_d),
                "refreshed_at": now,
            }
        )
    return out


def _fundamentals(data_dir: Path, now: datetime) -> list[dict[str, Any]]:
    from retcom_market.strategies.data import FUND_FILE, load_fundamentals

    out = []
    for sym, rows in load_fundamentals(data_dir / FUND_FILE).items():
        ends = sorted(
            date.fromisoformat(str(r["period_end"])) if r.get("period_end") else r["filed_on"]
            for r in rows
        )
        n = len(ends)
        out.append(
            {
                "symbol": sym[:64],
                "category": "fundamentals",
                "source": FUND_FILE[:40],
                "exchange": "NSE",
                "first_date": ends[0] if ends else None,
                "last_date": ends[-1] if ends else None,
                "rows": n,
                "expected": None,
                "gaps": None,
                "years": Decimal(n),  # annual periods held
                "status": "missing" if n == 0 else ("ok" if n >= TARGET_YEARS else "partial"),
                "refreshed_at": now,
            }
        )
    return out


def _chains(s: Session, now: datetime) -> list[dict[str, Any]]:
    c = mdb.ChainSnapshot
    agg = s.execute(
        select(
            c.underlying,
            func.min(c.ts).label("first"),
            func.max(c.ts).label("last"),
            func.count(func.distinct(c.ts)).label("n"),
        ).group_by(c.underlying)
    ).all()
    return [
        {
            "symbol": r.underlying[:64],
            "category": "option_chain",
            "source": "md.chain_snapshots",
            "exchange": "NFO",
            "first_date": r.first.astimezone(IST).date(),
            "last_date": r.last.astimezone(IST).date(),
            "rows": int(r.n),  # snapshots, not days
            "expected": None,
            "gaps": None,
            "years": _years(r.first.date(), r.last.date()),
            "status": "partial",  # no free historical chains: forward recording only
            "refreshed_at": now,
        }
        for r in agg
    ]


def refresh(
    engine: Engine,
    data_dir: Path | None,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> dict[str, int]:
    """Recompute and upsert ``md.data_coverage``. Returns rows written per category."""
    t = now()
    with Session(engine) as s:
        rows = _bars_1d(s, t) + _chains(s, t)
    if data_dir is not None:
        rows += _fundamentals(data_dir, t)
    if rows:
        tbl = mdb.DataCoverage
        for i in range(0, len(rows), 1000):
            stmt = insert(tbl).values(rows[i : i + 1000])
            stmt = stmt.on_conflict_do_update(
                index_elements=[tbl.symbol, tbl.category, tbl.source],
                set_={
                    k: stmt.excluded[k]
                    for k in rows[0]
                    if k not in ("symbol", "category", "source")
                },
            )
            with engine.begin() as c:
                c.execute(stmt)
    return dict(Counter(r["category"] for r in rows))


def report(engine: Engine, stale_after: timedelta = timedelta(days=2)) -> dict[str, Any]:
    """Summary per category: symbols by status, median years, how many reach the target."""
    tbl = mdb.DataCoverage
    with Session(engine) as s:
        rows = s.execute(
            select(tbl.category, tbl.status, tbl.years, tbl.refreshed_at, tbl.last_date)
        ).all()
    out: dict[str, Any] = {}
    for cat in sorted({r.category for r in rows}):
        rs = [r for r in rows if r.category == cat]
        yrs = [float(r.years) for r in rs if r.years is not None]
        refreshed = max(r.refreshed_at for r in rs)
        out[cat] = {
            "symbols": len(rs),
            "by_status": dict(Counter(r.status for r in rs)),
            "median_years": round(median(yrs), 2) if yrs else None,
            f"at_least_{TARGET_YEARS}y": sum(1 for y in yrs if y >= TARGET_YEARS),
            "newest": max((r.last_date for r in rs if r.last_date), default=None),
            "refreshed_at": refreshed,
            "report_stale": datetime.now(UTC) - refreshed > stale_after,
        }
    return out

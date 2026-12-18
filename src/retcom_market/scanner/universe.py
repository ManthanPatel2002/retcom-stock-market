"""Daily universe snapshot: every NSE cash symbol we hold bars for, in or out with a reason.

Liquidity uses the advisor scanner's rule (``advisor/scan.py``: ADV(20) ≥ ₹10 crore, value
traded = close × volume). A symbol needs ``MIN_BARS`` daily bars (the templates look back 260)
and a bar within ``STALE_DAYS`` of the scan day. F&O = has an active NFO future.
Point-in-time backtests keep using ``strategies/universe.py``; this is the live scan universe.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from retcom_market.advisor.scan import ADV_MIN_INR
from retcom_market.hist import db as hdb
from retcom_market.md import db as mdb

IST = ZoneInfo("Asia/Kolkata")
CRORE = Decimal(10_000_000)
ADV_MIN_CR = ADV_MIN_INR / CRORE
ADV_DAYS = 20
MIN_BARS = 260
STALE_DAYS = 7


@dataclass(frozen=True)
class Member:
    symbol: str
    exchange: str
    token: str
    fno: bool
    included: bool
    reason: str
    adv_inr_cr: Decimal | None
    last_bar: date | None
    bars: int


def _end(day: date) -> datetime:
    return datetime.combine(day + timedelta(days=1), time(0), IST)


def reason_for(bars: int, last: date | None, adv_cr: Decimal | None, day: date) -> str:
    if bars == 0 or last is None:
        return "no_bars"
    if bars < MIN_BARS:
        return "short"
    if (day - last).days > STALE_DAYS:
        return "stale"
    if adv_cr is None or adv_cr < ADV_MIN_CR:
        return "illiquid"
    return "ok"


def build(engine: Engine, day: date) -> list[Member]:
    c, sec = hdb.Candle1d, hdb.Security
    end = _end(day)
    with Session(engine) as s:
        secs = s.scalars(
            select(sec).where(sec.exchange == "NSE", sec.kind == "EQ", sec.active)
        ).all()
        counts = {
            r.security_id: (int(r.n), r.last)
            for r in s.execute(
                select(c.security_id, func.count().label("n"), func.max(c.ts).label("last"))
                .where(c.ts < end, c.ts >= end - timedelta(days=550))
                .group_by(c.security_id)
            )
        }
        rn = func.row_number().over(partition_by=c.security_id, order_by=c.ts.desc()).label("rn")
        recent = (
            select(c.security_id, (c.close_p * c.volume).label("tv"), rn)
            .where(c.ts < end, c.ts >= end - timedelta(days=60))
            .subquery()
        )
        adv = {
            r.security_id: Decimal(r.tv) / 100 / CRORE
            for r in s.execute(
                select(recent.c.security_id, func.avg(recent.c.tv).label("tv"))
                .where(recent.c.rn <= ADV_DAYS)
                .group_by(recent.c.security_id)
            )
            if r.tv is not None
        }
        fno = set(
            s.scalars(
                select(mdb.Instrument.underlying).where(
                    mdb.Instrument.exchange == "NFO",
                    mdb.Instrument.kind == "FUT",
                    mdb.Instrument.active,
                )
            ).all()
        )
    out = []
    for x in secs:
        n, last_ts = counts.get(x.security_id, (0, None))
        last = last_ts.astimezone(IST).date() if last_ts else None
        a = adv.get(x.security_id)
        a = a.quantize(Decimal("0.01")) if a is not None else None
        why = reason_for(n, last, a, day)
        out.append(
            Member(x.symbol, x.exchange, x.token, x.symbol in fno, why == "ok", why, a, last, n)
        )
    return out


def save(engine: Engine, day: date, members: list[Member]) -> int:
    if not members:
        return 0
    rows: list[dict[str, Any]] = [{"day": day, **m.__dict__} for m in members]
    t = mdb.UniverseMember
    with engine.begin() as c:
        for i in range(0, len(rows), 1000):
            stmt = insert(t).values(rows[i : i + 1000])
            c.execute(
                stmt.on_conflict_do_update(
                    index_elements=[t.day, t.symbol],
                    set_={k: stmt.excluded[k] for k in rows[0] if k not in ("day", "symbol")},
                )
            )
    return len(rows)


def included(engine: Engine, day: date) -> list[str]:
    t = mdb.UniverseMember
    with Session(engine) as s:
        return list(
            s.scalars(select(t.symbol).where(t.day == day, t.included).order_by(t.symbol)).all()
        )

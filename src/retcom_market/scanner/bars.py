"""Daily bars for many symbols at once from ``hist.candles_1d`` (paise → ₹), newest ``n`` per
symbol up to a day. Index bars map ``md/bulk.py`` INDEX_JOBS names (NIFTY, INDIAVIX, ...) to their
hist securities by (exchange, token)."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from retcom_market.advisor.indicators import Bar
from retcom_market.hist import db as hdb
from retcom_market.md.bulk import INDEX_JOBS

IST = ZoneInfo("Asia/Kolkata")
PAISE = Decimal(100)
LOOKBACK_BARS = 300  # templates need 260; a little slack for holidays
BATCH = 200


def _window(day: date, n: int) -> tuple[datetime, datetime]:
    end = datetime.combine(day + timedelta(days=1), time(0), IST)
    return end - timedelta(days=int(n * 1.6) + 30), end


def _load(s: Session, ids: dict[int, str], day: date, n: int) -> dict[str, list[Bar]]:
    c = hdb.Candle1d
    lo, hi = _window(day, n)
    out: dict[str, list[Bar]] = defaultdict(list)
    for r in s.execute(
        select(c.security_id, c.ts, c.open_p, c.high_p, c.low_p, c.close_p, c.volume)
        .where(c.security_id.in_(list(ids)), c.ts >= lo, c.ts < hi)
        .order_by(c.security_id, c.ts)
    ):
        out[ids[r.security_id]].append(
            Bar(
                r.ts,
                Decimal(r.open_p) / PAISE,
                Decimal(r.high_p) / PAISE,
                Decimal(r.low_p) / PAISE,
                Decimal(r.close_p) / PAISE,
                int(r.volume or 0),
            )
        )
    return {k: v[-n:] for k, v in out.items()}


def load_daily(
    engine: Engine, symbols: Sequence[str], day: date, n: int = LOOKBACK_BARS
) -> dict[str, list[Bar]]:
    sec = hdb.Security
    out: dict[str, list[Bar]] = {}
    with Session(engine) as s:
        ids = {
            r.security_id: r.symbol
            for r in s.execute(
                select(sec.security_id, sec.symbol).where(
                    sec.exchange == "NSE", sec.kind == "EQ", sec.symbol.in_(list(symbols))
                )
            )
        }
        keys = list(ids)
        for i in range(0, len(keys), BATCH):
            out |= _load(s, {k: ids[k] for k in keys[i : i + BATCH]}, day, n)
    return out


def load_index(engine: Engine, day: date, n: int = LOOKBACK_BARS) -> dict[str, list[Bar]]:
    sec = hdb.Security
    with Session(engine) as s:
        ids: dict[int, str] = {}
        for name, ex, tok in INDEX_JOBS:
            sid = s.scalar(select(sec.security_id).where(sec.exchange == ex, sec.token == tok))
            if sid is not None:
                ids[sid] = name
        return _load(s, ids, day, n) if ids else {}

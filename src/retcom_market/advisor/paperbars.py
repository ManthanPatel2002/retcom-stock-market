"""Prices for open paper trades, each from its own market (never a neighbour or a model):

- stocks held for days: our final daily bars (a bar still forming could close a trade too early),
- intraday stocks: the broker's 1-minute bars from the day of the idea,
- options: traded 1-minute prices of every leg, added up to the structure's net premium. A minute
  counts only when all legs traded. Trades held for days get one bar per finished day.

A trade without usable prices stays open and is reported as ``no_price_data``; nothing is guessed.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Mapping, Sequence
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from functools import partial
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import Engine, select

from retcom_market.advisor.indicators import Bar
from retcom_market.md import bulk
from retcom_market.md import db as mdb

log = logging.getLogger("retcom.advisor.paperbars")
IST = ZoneInfo("Asia/Kolkata")
INTRADAY_DAYS = 5  # enough for the next session's first bar, which expires an unfilled idea
MAX_WAIT_S = 120  # for a busy broker, per update; the next update asks again
SCALE = (Decimal("0.7"), Decimal("1.4"))  # entry vs last close; outside = split since the idea
Bars = list[Bar]


def same_scale(entry: Decimal, bars: Sequence[Bar], created: datetime) -> bool:
    """False when stored prices were adjusted (split, bonus) after the idea was written."""
    before = [b for b in bars if b.ts < created]
    return bool(before) and SCALE[0] <= entry / before[-1].close <= SCALE[1]


def legs_of(cand: Mapping[str, Any]) -> list[tuple[int, Decimal, str]]:
    """(+ratio bought / -ratio sold, strike, CE|PE) for each leg of an option candidate."""
    legs = cand.get("legs") or []
    if legs:
        return [
            (
                int(x.get("ratio", 1)) * (1 if x["side"] == "buy" else -1),
                Decimal(str(x["strike"])),
                str(x["option_type"]),
            )
            for x in legs
        ]
    i = cand["instrument"]
    return [(1, Decimal(str(i["strike"])), str(i["option_type"]))]


def combine(legs: Sequence[tuple[int, Sequence[Bar]]], credit: bool) -> Bars:
    """Net premium per minute from the legs' closes (their highs and lows happen at different
    moments, so adding those up would invent prices)."""
    by = [{b.ts: b for b in bars} for _, bars in legs]
    if not by:
        return []
    out = []
    for ts in sorted(set(by[0]).intersection(*by[1:])):
        net = sum((w * m[ts].close for (w, _), m in zip(legs, by, strict=True)), Decimal(0))
        px = -net if credit else net
        if px > 0:
            out.append(Bar(ts, px, px, px, px, min(m[ts].volume for m in by)))
    return out


def per_day(bars: Sequence[Bar], now: datetime) -> Bars:
    """One bar per finished day, stamped at IST midnight like the daily files."""
    days: dict[date, Bars] = {}
    for b in bars:
        days.setdefault(b.ts.astimezone(IST).date(), []).append(b)
    out = []
    for d, x in sorted(days.items()):
        ts = datetime.combine(d, time(0), IST)
        if not bulk.unfinished(ts, "ONE_DAY", now):
            hi, lo = max(b.high for b in x), min(b.low for b in x)
            out.append(Bar(ts, x[0].open, hi, lo, x[-1].close, sum(b.volume for b in x)))
    return out


def leg_tokens(eng: Engine, und: str, expiry: date, legs: Sequence[Any]) -> list[str] | None:
    """Broker tokens of the legs (expired contracts too); None if one is not in the master."""
    i = mdb.Instrument
    with eng.connect() as c:
        rows = c.execute(
            select(i.strike, i.kind, i.token).where(
                i.exchange == "NFO",
                i.underlying == und,
                i.expiry == expiry,
                i.kind.in_(("CE", "PE")),
            )
        ).all()
    by = {(Decimal(k), str(kind)): str(t) for k, kind, t in rows if k is not None}
    toks = [by.get((k, kind)) for _, k, kind in legs]
    return None if None in toks else [t for t in toks if t is not None]


async def fetch_minutes(
    client: Any, recs: Sequence[Any], eng: Engine, now: datetime, sleep: Any = asyncio.sleep
) -> dict[str, Bars]:
    """Rec id -> 1-minute bars (stocks) or net premium bars (options)."""
    from retcom_market.strategies.live import patient

    waited: dict[str, Any] = {}
    seen: dict[tuple[str, str, datetime], Bars | None] = {}

    async def minutes(exchange: str, token: str, start: datetime, end: datetime) -> Bars | None:
        key = (exchange, token, start)
        if key not in seen:
            ask = partial(client.candles, exchange, token, "ONE_MINUTE", start, end)
            cs = await patient(ask, waited, sleep, MAX_WAIT_S)
            seen[key] = (
                None
                if cs is None
                else [
                    Bar(c.ts, c.open, c.high, c.low, c.close, int(c.volume))
                    for c in cs
                    if not bulk.unfinished(c.ts, "ONE_MINUTE", now)
                ]
            )
        return seen[key]

    stocks = {j.name: j for j in bulk.universe(eng)}
    out: dict[str, Bars] = {}
    for r in recs:
        day = r.created_at.astimezone(IST).date()
        start = datetime.combine(day, time(9, 15), IST)
        if r.segment != "options":
            j = stocks.get(r.symbol)
            if j is None:
                continue
            got = await minutes(
                j.exchange, j.token, start, min(now, start + timedelta(days=INTRADAY_DAYS))
            )
            if got:
                out[r.id] = got
            continue
        cand = r.record["candidate"]
        legs = legs_of(cand)
        expiry = date.fromisoformat(str(cand["instrument"]["expiry"]))
        toks = leg_tokens(eng, r.symbol, expiry, legs)
        end = min(now, datetime.combine(expiry, time(15, 30), IST))
        if toks is None or start >= end:
            continue
        series = [await minutes("NFO", t, start, end) for t in toks]
        if all(series):
            weighted = [(w, x or []) for (w, _, _), x in zip(legs, series, strict=True)]
            net = combine(weighted, credit=r.side == "sell")
            out[r.id] = net if r.timeframe == "intraday" else per_day(net, now)
    return out


def _broker_minutes(recs: Sequence[Any], eng: Engine, now: datetime) -> dict[str, Bars]:
    from retcom_market.md.__main__ import _client, _redis
    from retcom_market.md.settings import MdSettings
    from retcom_market.md.smartapi import SmartApiError

    ms = MdSettings()
    if not ms.has_angel_credentials() or ms.redis_url is None:
        return {}

    async def go() -> dict[str, Bars]:
        redis = _redis(ms)  # one request budget with the live feed and the other jobs
        c = _client(ms, redis)
        try:
            await c.login()
            return await fetch_minutes(c, recs, eng, now)
        finally:
            await c.close()
            await redis.aclose()

    try:
        return asyncio.run(go())
    except SmartApiError as e:
        log.warning("paper prices: broker %s", e.kind)
        return {}


def _daily(recs: Sequence[Any], eng: Engine, now: datetime) -> dict[str, Bars]:
    from retcom_market.md.settings import MdSettings
    from retcom_market.strategies.data import load_daily

    want = {r.symbol for r in recs}
    jobs = [j for j in bulk.universe(eng) if j.name in want]
    first = min(r.created_at for r in recs).astimezone(IST).date() - timedelta(days=15)
    root = MdSettings().data_dir() / "hist"
    return load_daily(root, jobs, first, now.astimezone(IST).date())


def bars_for(
    recs: Sequence[Any],
    now: datetime,
    fallback: Callable[[], Mapping[str, Any]],
    minutes: Callable[[Sequence[Any], Engine, datetime], dict[str, Bars]] = _broker_minutes,
) -> Callable[[Any], Bars | None]:
    """Price lookup for ``store.update_paper``. ``fallback``: cached daily histories, used for a
    symbol without a daily file. No open trades = no database or network use."""
    if not recs:
        return lambda r: None
    from retcom_market.md.settings import MdSettings

    url = MdSettings().database_url
    if url is None:
        eng = None
    else:
        from sqlalchemy import create_engine

        eng = create_engine(url.get_secret_value(), pool_pre_ping=True)
    try:
        fast = [r for r in recs if r.timeframe == "intraday" or r.segment == "options"]
        slow = [r for r in recs if r not in fast]
        quick = minutes(fast, eng, now) if fast and eng is not None else {}
        daily = _daily(slow, eng, now) if slow and eng is not None else {}
    finally:
        if eng is not None:
            eng.dispose()
    if any(r.symbol not in daily for r in slow):
        hist = fallback()
        for r in slow:
            h = hist.get(r.symbol)
            if r.symbol not in daily and h and h.bars:
                daily[r.symbol] = list(h.bars)

    def look(r: Any) -> Bars | None:
        if r.timeframe == "intraday" or r.segment == "options":
            return quick.get(r.id)
        bars = [b for b in daily.get(r.symbol, []) if not bulk.unfinished(b.ts, "ONE_DAY", now)]
        if not bars or not same_scale(r.entry, bars, r.created_at):
            return None
        return bars

    return look

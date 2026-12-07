"""Indian market history from Angel One SmartAPI (read-only data endpoints).

Replaces Yahoo for Indian stocks and indices (Yahoo stays only for global cues). Daily candles are
adjusted for bonuses/splits (probed 2026-12-07 on RELIANCE's Oct-2024 1:1 bonus). Tokens come from
``md.instruments`` (synced daily). One login per batch; the client's rate limiter keeps us well
under SmartAPI's limits. Failures are reported per symbol, never filled with made-up data.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Iterable, Mapping
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.engine import Engine

from retcom_market.advisor.data.market import History
from retcom_market.advisor.indicators import Bar
from retcom_market.md import db as mdb
from retcom_market.md.smartapi import SmartApiClient, SmartApiError

# advisor index key -> (exchange, Angel token); tokens checked against md.instruments 2026-12-07
INDEX_TOKENS: dict[str, tuple[str, str]] = {
    "NIFTY": ("NSE", "99926000"),
    "BANKNIFTY": ("NSE", "99926009"),
    "INDIAVIX": ("NSE", "99926017"),
    "FINNIFTY": ("NSE", "99926037"),
    "MIDCPNIFTY": ("NSE", "99926074"),
    "SENSEX": ("BSE", "99919000"),
}
PERIOD_DAYS = {"1mo": 31, "3mo": 92, "6mo": 183, "1y": 366, "2y": 731, "5y": 1827}
# 1m: 20 calendar days keeps responses under SmartAPI's ~8,000-row cap (see md/backfill.ROW_CAP).
MAX_DAYS_PER_CALL = {"ONE_DAY": 2000, "ONE_MINUTE": 20, "FIVE_MINUTE": 100, "FIFTEEN_MINUTE": 200}
# The client already backs off per call; symbols still throttled get one more try after a pause.
SECOND_PASS_WAIT_S = 20.0

ClientFactory = Callable[[], SmartApiClient]


def resolve_tokens(engine: Engine, keys: Iterable[str]) -> dict[str, tuple[str, str]]:
    """Advisor keys (NSE symbols or index keys) -> (exchange, token). Unknown keys are left out."""
    out: dict[str, tuple[str, str]] = {}
    syms = []
    for k in keys:
        if k in INDEX_TOKENS:
            out[k] = INDEX_TOKENS[k]
        else:
            syms.append(k)
    if not syms:
        return out
    inst = mdb.Instrument
    names = set(syms) | {f"{s}-EQ" for s in syms}
    q = select(inst.symbol, inst.token).where(
        inst.active, inst.exchange == "NSE", inst.kind == "EQ", or_(inst.symbol.in_(names))
    )
    with engine.connect() as c:
        rows = {str(sym): str(tok) for sym, tok in c.execute(q)}
    for s in syms:
        tok = rows.get(f"{s}-EQ") or rows.get(s)  # prefer the EQ series over BE/BZ
        if tok:
            out[s] = ("NSE", tok)
    return out


def windows(start: datetime, end: datetime, max_days: int) -> list[tuple[datetime, datetime]]:
    """Split [start, end] into SmartAPI-sized request windows (oldest first)."""
    if start >= end:
        return []
    out, a = [], start
    while a < end:
        b = min(end, a + timedelta(days=max_days))
        out.append((a, b))
        a = b
    return out


def to_bars(candles: Iterable[Any]) -> list[Bar]:
    seen: dict[datetime, Bar] = {}
    for c in candles:
        seen[c.ts] = Bar(c.ts, c.open, c.high, c.low, c.close, max(int(c.volume), 0))
    return [seen[t] for t in sorted(seen)]


class AngelHistory:
    """Same ``histories(tickers, period)`` shape as ``YahooDaily``; keys are what matters here
    (NSE symbols or index keys); the Yahoo ticker values are ignored."""

    def __init__(
        self,
        engine: Engine,
        client_factory: ClientFactory,
        interval: str = "ONE_DAY",
        now_fn: Callable[[], datetime] | None = None,
        second_pass_wait: float = SECOND_PASS_WAIT_S,
    ) -> None:
        self.engine, self.factory, self.interval = engine, client_factory, interval
        self.now = now_fn or (lambda: datetime.now(UTC))
        self.second_pass_wait = second_pass_wait

    def histories(self, tickers: Mapping[str, str], period: str = "2y") -> dict[str, History]:
        return asyncio.run(self.ahistories(list(tickers), PERIOD_DAYS.get(period, 731)))

    async def ahistories(self, keys: list[str], days: int) -> dict[str, History]:
        toks = resolve_tokens(self.engine, keys)
        out = {k: History(k, "angel", [], errors=["not_in_instrument_master"]) for k in keys}
        if not toks:
            return out
        end = self.now()
        start = end - timedelta(days=days)
        c = self.factory()
        try:
            await c.login()
            await self._fetch(c, toks, start, end, out)
            retry = {k: v for k, v in toks.items() if "angel:rate_limited" in out[k].errors}
            if retry:
                await asyncio.sleep(self.second_pass_wait)
                await self._fetch(c, retry, start, end, out)
            await c.logout()
        except SmartApiError as e:
            for key in toks:
                if not out[key].bars:
                    out[key] = History(key, "angel", [], errors=[f"angel_login:{e}"])
        finally:
            await c.close()
        return out

    async def _fetch(
        self,
        c: Any,
        toks: Mapping[str, tuple[str, str]],
        start: datetime,
        end: datetime,
        out: dict[str, History],
    ) -> None:
        for key, (exch, tok) in toks.items():
            candles: list[Any] = []
            err: list[str] = []
            for a, b in windows(start, end, MAX_DAYS_PER_CALL.get(self.interval, 30)):
                try:
                    candles += await c.candles(exch, tok, self.interval, a, b)
                except SmartApiError as e:
                    err.append(f"angel:{e}")
                    break
            bars = to_bars(candles)
            errs = err or ([] if bars else ["empty"])
            out[key] = History(key, f"angel:{exch}:{tok}", bars, 0, errs)

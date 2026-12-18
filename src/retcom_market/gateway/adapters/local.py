"""Direct adapters over our own stores and the existing clients. They implement the same
Protocols as the MCP adapters (``gateway/interfaces.py``).

- ``angel_cache``: latest tick from Redis ``md:q:<token>`` (written by ``retcom-md`` from the
  Angel One SmartAPI feed). It never logs in, because Angel allows one session at a time.
  A tick older than ``max_age`` is reported as ``no_data``, never as live.
- ``hist_db``: daily/1-minute bars from ``hist.candles_*`` (paise → rupees), falling back to
  ``md.candles_*``.
- ``yahoo``: the existing ``providers/yahoo.py`` (delayed quotes).
- ``fundamentals_file``: ``fundamentals_hist.json`` (annual, point in time by filing lag).
- ``news_db``: the RSS news store (``news.items``); titles and summaries are untrusted text.
- ``chain_snapshots``: recorded chains (``md.chain_snapshots``); empty until the recorder runs.

All DB work is synchronous SQLAlchemy run in a worker thread; every query is parameterized
through the ORM.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Protocol
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from retcom_market.gateway.interfaces import NoData, NotSupported, ProviderError
from retcom_market.gateway.models import (
    Bar,
    BarSeries,
    Category,
    FundamentalPeriod,
    InstrumentRef,
    NewsItem,
    OptionChain,
    OptionQuote,
    Provenance,
    Quote,
    fingerprint,
    missing,
    status_for,
)
from retcom_market.hist import db as hdb
from retcom_market.md import bus
from retcom_market.md import db as mdb
from retcom_market.news import db as ndb

IST = ZoneInfo("Asia/Kolkata")
PAISE = Decimal(100)
MAX_BARS = 6000


def _dec(v: Any) -> Decimal | None:
    if v is None or v == "":
        return None
    try:
        d = Decimal(str(v))
    except InvalidOperation:
        return None
    return d if d.is_finite() else None


def _sym(s: str) -> str:
    return s.strip().upper()


class _AsyncGet(Protocol):
    async def get(self, name: str) -> Any: ...


def nse_eq(s: Session, symbol: str) -> mdb.Instrument | None:
    """The NSE cash instrument (Angel master: symbol ``RELIANCE-EQ``, underlying ``RELIANCE``);
    the EQ series wins over BE/BZ/SM. Indices match on symbol with kind ``IDX``."""
    i = mdb.Instrument
    rows = s.scalars(
        select(i)
        .where(i.underlying == symbol, i.exchange == "NSE", i.kind.in_(("EQ", "IDX")), i.active)
        .limit(5)
    ).all()
    return min(rows, key=lambda r: (r.symbol != f"{symbol}-EQ", r.symbol), default=None)


@dataclass
class AngelCache:
    engine: Engine
    redis: _AsyncGet | None
    max_age: timedelta = timedelta(minutes=2)
    now: Callable[[], datetime] = lambda: datetime.now(UTC)
    name: str = "angel_cache"

    def categories(self) -> frozenset[Category]:
        return frozenset({"quote"})

    async def health(self) -> dict[str, object]:
        if self.redis is None:
            raise ProviderError(self.name, "no_redis")
        ping = getattr(self.redis, "ping", None)
        if ping is not None:
            await ping()
        return {"redis": "reachable"}

    async def quote(self, ref: InstrumentRef) -> Quote:
        if self.redis is None:
            raise ProviderError(self.name, "no_redis")
        sym = _sym(ref.symbol)

        def token() -> str | None:
            with Session(self.engine) as s:
                inst = nse_eq(s, sym)
                return inst.token if inst else None

        tok = ref.token or await asyncio.to_thread(token)
        if tok is None:
            raise NoData(self.name, f"no NSE token for {sym}")
        raw = await self.redis.get(bus.qkey(tok))
        if not raw:
            raise NoData(self.name, "no tick cached")
        q = json.loads(raw)
        ltp = _dec(q.get("p"))
        try:
            ts = datetime.fromisoformat(str(q.get("ts")))
        except ValueError as e:
            raise ProviderError(self.name, "bad_tick_time") from e
        if ts.tzinfo is None:
            raise ProviderError(self.name, "naive_tick_time")
        if ltp is None or ltp <= 0:
            raise NoData(self.name, "no price in tick")
        if self.now() - ts > self.max_age:
            raise NoData(self.name, "tick older than the live limit")
        bids, asks = q.get("b") or [], q.get("a") or []
        bid = _dec(bids[0][0]) if bids else None
        ask = _dec(asks[0][0]) if asks else None
        o, h, lo, c = (_dec(q.get(k)) for k in ("o", "h", "l", "c"))
        miss = missing(open=o, high=h, low=lo, prev_close=c, bid=bid, ask=ask)
        return Quote(
            instrument=ref.model_copy(update={"token": tok}),
            ts=ts.astimezone(UTC),
            ltp=ltp,
            open=o,
            high=h,
            low=lo,
            prev_close=c,
            volume=int(q["v"]) if isinstance(q.get("v"), int) else None,
            bid=bid,
            ask=ask,
            prov=Provenance(
                provider=self.name,
                tool="redis md:q",
                source_ts=ts.astimezone(UTC),
                retrieved_at=self.now(),
                freshness="realtime",
                delay_seconds=max(0, int((self.now() - ts).total_seconds())),
                missing_fields=miss,
                validation_status=status_for(miss, ()),
            ),
        )


@dataclass
class HistDb:
    engine: Engine
    now: Callable[[], datetime] = lambda: datetime.now(UTC)
    name: str = "hist_db"

    def categories(self) -> frozenset[Category]:
        return frozenset({"bars_1d", "bars_1m"})

    async def health(self) -> dict[str, object]:
        def q() -> int:
            with Session(self.engine) as s:
                return int(s.scalar(select(func.count()).select_from(hdb.Security)) or 0)

        return {"securities": await asyncio.to_thread(q)}

    def _load(self, ref: InstrumentRef, interval: str, start: date, end: date) -> BarSeries:
        sym = _sym(ref.symbol)
        lo = datetime.combine(start, time(0), IST).astimezone(UTC)
        hi = datetime.combine(end + timedelta(days=1), time(0), IST).astimezone(UTC)
        hist_model: type[hdb.Candle1d] | type[hdb.Candle1m]
        md_model: type[mdb.Candle1d] | type[mdb.Candle1m]
        if interval == "1d":
            hist_model, md_model = hdb.Candle1d, mdb.Candle1d
        elif interval == "1m":
            hist_model, md_model = hdb.Candle1m, mdb.Candle1m
        else:
            raise NotSupported(self.name, f"interval {interval}")
        bars: list[Bar] = []
        source = ""
        with Session(self.engine) as s:
            sec = s.scalars(
                select(hdb.Security)
                .where(hdb.Security.symbol == sym, hdb.Security.exchange == ref.exchange)
                .order_by(hdb.Security.active.desc())
                .limit(1)
            ).first()
            if sec is not None:
                c = hist_model
                rows = s.execute(
                    select(c.ts, c.open_p, c.high_p, c.low_p, c.close_p, c.volume)
                    .where(c.security_id == sec.security_id, c.ts >= lo, c.ts < hi)
                    .order_by(c.ts)
                    .limit(MAX_BARS)
                ).all()
                bars = [
                    Bar(
                        ts=r.ts,
                        interval=interval,  # type: ignore[arg-type]
                        open=Decimal(r.open_p) / PAISE,
                        high=Decimal(r.high_p) / PAISE,
                        low=Decimal(r.low_p) / PAISE,
                        close=Decimal(r.close_p) / PAISE,
                        volume=int(r.volume or 0),
                        # adjustment status per series: docs/HISTORICAL_DATA_QUALITY.md §6
                        adjusted="unknown",
                    )
                    for r in rows
                ]
                source = f"hist.candles_{interval}"
            if not bars:
                inst = nse_eq(s, sym)
                if inst is not None:
                    m = md_model
                    mrows = s.execute(
                        select(m.ts, m.open, m.high, m.low, m.close, m.volume)
                        .where(m.token == inst.token, m.ts >= lo, m.ts < hi)
                        .order_by(m.ts)
                        .limit(MAX_BARS)
                    ).all()
                    bars = [
                        Bar(
                            ts=r.ts,
                            interval=interval,  # type: ignore[arg-type]
                            open=Decimal(r.open),
                            high=Decimal(r.high),
                            low=Decimal(r.low),
                            close=Decimal(r.close),
                            volume=int(r.volume or 0),
                        )
                        for r in mrows
                    ]
                    source = f"md.candles_{interval}"
        if not bars:
            raise NoData(self.name, f"no {interval} bars for {sym}")
        return BarSeries(
            instrument=ref,
            interval=interval,  # type: ignore[arg-type]
            bars=tuple(bars),
            prov=Provenance(
                provider=self.name,
                tool=source,
                source_ts=bars[-1].ts,
                retrieved_at=self.now(),
                freshness="eod",
            ),
        )

    async def bars(self, ref: InstrumentRef, interval: str, start: date, end: date) -> BarSeries:
        return await asyncio.to_thread(self._load, ref, interval, start, end)


@dataclass
class YahooQuotes:
    provider: Any = None  # providers.yahoo.YahooQuoteProvider (lazy: imports yfinance)
    now: Callable[[], datetime] = lambda: datetime.now(UTC)
    name: str = "yahoo"

    def categories(self) -> frozenset[Category]:
        return frozenset({"quote"})

    async def health(self) -> dict[str, object]:
        return {"note": "no cheap health call; checked by real requests"}

    async def quote(self, ref: InstrumentRef) -> Quote:
        from retcom_market.errors import MarketDataError, QuoteNotFoundError
        from retcom_market.models import Exchange
        from retcom_market.providers.yahoo import YahooQuoteProvider

        if ref.exchange not in ("NSE", "BSE"):
            raise NotSupported(self.name, ref.exchange)
        p = self.provider or YahooQuoteProvider()
        try:
            q = await asyncio.to_thread(p.get_quote, ref.symbol, Exchange(ref.exchange))
        except QuoteNotFoundError as e:
            raise NoData(self.name, "symbol not found") from e
        except MarketDataError as e:
            raise ProviderError(self.name, "upstream_error", retryable=True) from e
        return Quote(
            instrument=ref,
            ts=q.as_of,
            ltp=q.price,
            prov=Provenance(
                provider=self.name,
                tool="yfinance history(5d, 1m)",
                source_ts=q.as_of,
                retrieved_at=self.now(),
                freshness="delayed",  # Yahoo does not state the delay; never shown as live
                missing_fields=("open", "high", "low", "prev_close", "volume", "bid", "ask"),
                validation_status="partial",
            ),
        )


@dataclass
class FundamentalsFile:
    data_dir: Path
    now: Callable[[], datetime] = lambda: datetime.now(UTC)
    name: str = "fundamentals_file"
    _cache: dict[str, Any] = field(default_factory=dict)

    def categories(self) -> frozenset[Category]:
        return frozenset({"fundamentals"})

    def _rows(self) -> dict[str, list[dict[str, Any]]]:
        from retcom_market.strategies.data import FUND_FILE, load_fundamentals

        p = self.data_dir / FUND_FILE
        if not p.is_file():
            raise ProviderError(self.name, "file_missing", FUND_FILE)
        key = f"{p}:{p.stat().st_mtime_ns}"
        if self._cache.get("key") != key:
            self._cache = {"key": key, "rows": load_fundamentals(p)}
        rows: dict[str, list[dict[str, Any]]] = self._cache["rows"]
        return rows

    async def health(self) -> dict[str, object]:
        rows = await asyncio.to_thread(self._rows)
        return {"symbols": len(rows)}

    async def fundamentals(self, symbol: str) -> list[FundamentalPeriod]:
        rows = (await asyncio.to_thread(self._rows)).get(_sym(symbol))
        if not rows:
            raise NoData(self.name, f"no fundamentals for {symbol}")
        out = []
        for r in rows:
            rev, pat, ebit = (
                _dec(r.get("revenue_cr")),
                _dec(r.get("pat_cr")),
                _dec(r.get("ebit_cr")),
            )
            cfo, eq, sh = _dec(r.get("cfo_cr")), _dec(r.get("equity_cr")), _dec(r.get("shares_cr"))
            debt = _dec(r.get("total_debt_cr"))
            metrics: dict[str, Decimal | None] = {
                "revenue": rev,
                "operating_income": ebit,
                "net_profit": pat,
                "cash_from_operations": cfo,
                "shares_outstanding": sh,
                "eps": (pat / sh).quantize(Decimal("0.01")) if pat is not None and sh else None,
                "roe": (pat / eq).quantize(Decimal("0.0001")) if pat is not None and eq else None,
                "debt_to_equity": (debt / eq).quantize(Decimal("0.0001"))
                if debt is not None and eq
                else None,
                "net_margin": (pat / rev).quantize(Decimal("0.0001"))
                if pat is not None and rev
                else None,
            }
            miss = tuple(k for k, v in metrics.items() if v is None)
            pe = r.get("period_end")
            out.append(
                FundamentalPeriod(
                    symbol=_sym(symbol),
                    period_end=date.fromisoformat(str(pe)) if pe else r["filed_on"],
                    period_type="Y",
                    basis="unknown",
                    filed_on=r["filed_on"],
                    unit="mixed",  # *_cr in INR crore, shares in crore, ratios as fractions
                    metrics=metrics,
                    prov=Provenance(
                        provider=self.name,
                        tool="fundamentals_hist.json",
                        retrieved_at=self.now(),
                        freshness="snapshot",
                        missing_fields=miss,
                        validation_status=status_for(miss, ("revenue", "net_profit")),
                    ),
                )
            )
        return out


@dataclass
class NewsDb:
    engine: Engine
    now: Callable[[], datetime] = lambda: datetime.now(UTC)
    name: str = "news_db"

    def categories(self) -> frozenset[Category]:
        return frozenset({"news"})

    async def health(self) -> dict[str, object]:
        def q() -> datetime | None:
            with Session(self.engine) as s:
                return s.scalar(select(func.max(ndb.Item.fetched_at)))

        last = await asyncio.to_thread(q)
        return {"last_fetch": last.isoformat() if last else None}

    def _load(self, symbol: str | None, since: datetime, limit: int) -> list[NewsItem]:
        it, src = ndb.Item, ndb.Source
        stmt = (
            select(it, src.name, src.tier)
            .join(src, src.id == it.source_id)
            .where(it.published_at >= since, it.duplicate_of.is_(None))
            .order_by(it.published_at.desc())
            .limit(max(1, min(limit, 200)))
        )
        if symbol:
            stmt = stmt.where(it.symbols.contains([_sym(symbol)]))
        out = []
        with Session(self.engine) as s:
            for row, pub, tier in s.execute(stmt).all():
                out.append(
                    NewsItem(
                        kind="news",
                        title=row.title[:400],
                        publisher=(pub or "")[:120],
                        url=row.url if row.url.startswith(("https://", "http://")) else None,
                        published_at=row.published_at,
                        symbols=tuple(x for x in (row.symbols or []) if x)[:20],
                        sector=row.sectors[0] if row.sectors else None,
                        event_class=row.categories[0] if row.categories else None,
                        importance={"high": "high", "medium": "medium", "low": "low"}.get(
                            row.impact, "unknown"
                        ),  # type: ignore[arg-type]
                        credibility="official" if tier == 1 else "publisher",
                        snippet=(row.summary or "")[:500],
                        fingerprint=fingerprint(row.title, pub or "", row.published_at),
                        prov=Provenance(
                            provider=self.name,
                            tool="news.items",
                            source_url=row.url
                            if row.url.startswith(("https://", "http://"))
                            else None,
                            source_ts=row.published_at,
                            retrieved_at=row.fetched_at,
                            freshness="delayed",
                            untrusted_text=True,
                        ),
                    )
                )
        return out

    async def news(self, symbol: str | None, since: datetime, limit: int) -> list[NewsItem]:
        return await asyncio.to_thread(self._load, symbol, since, limit)


@dataclass
class ChainSnapshots:
    engine: Engine
    now: Callable[[], datetime] = lambda: datetime.now(UTC)
    max_age: timedelta = timedelta(minutes=5)
    name: str = "chain_snapshots"

    def categories(self) -> frozenset[Category]:
        return frozenset({"option_chain"})

    async def health(self) -> dict[str, object]:
        def q() -> datetime | None:
            with Session(self.engine) as s:
                return s.scalar(select(func.max(mdb.ChainSnapshot.ts)))

        last = await asyncio.to_thread(q)
        return {"last_snapshot": last.isoformat() if last else None}

    def _load(self, underlying: str, expiry: date | None) -> OptionChain:
        c = mdb.ChainSnapshot
        u = _sym(underlying)
        with Session(self.engine) as s:
            q = select(func.max(c.ts)).where(c.underlying == u)
            if expiry is not None:
                q = q.where(c.expiry == expiry)
            last = s.scalar(q)
            if last is None:
                raise NoData(self.name, f"no recorded chain for {u}")
            stmt = select(c).where(c.underlying == u, c.ts == last)
            if expiry is not None:
                stmt = stmt.where(c.expiry == expiry)
            rows = s.scalars(stmt).all()
            exp = expiry or min(r.expiry for r in rows)
            rows = [r for r in rows if r.expiry == exp]
            lots = {
                i.token: i.lot_size
                for i in s.scalars(
                    select(mdb.Instrument).where(mdb.Instrument.token.in_([r.token for r in rows]))
                )
            }
        stale = self.now() - last > self.max_age
        quotes = tuple(
            OptionQuote(
                underlying=u,
                expiry=r.expiry,
                strike=r.strike,
                opt=r.opt,  # type: ignore[arg-type]
                contract_id=r.token,
                lot_size=lots.get(r.token),
                ltp=r.ltp,
                bid=r.bid,
                ask=r.ask,
                volume=r.volume,
                oi=r.oi,
                iv=r.iv,
                greeks_source="none",
            )
            for r in sorted(rows, key=lambda r: (r.strike, r.opt))
        )
        upx = next((r.underlying_px for r in rows if r.underlying_px is not None), None)
        return OptionChain(
            underlying=u,
            expiry=exp,
            ts=last,
            underlying_px=upx,
            rows=quotes,
            prov=Provenance(
                provider=self.name,
                tool="md.chain_snapshots",
                source_ts=last,
                retrieved_at=self.now(),
                freshness="snapshot",
                delay_seconds=int((self.now() - last).total_seconds()),
                missing_fields=("delta", "gamma", "theta", "vega", "oi_change"),
                validation_status="partial",
                quality=Decimal("0.5") if stale else Decimal(1),
            ),
        )

    async def chain(self, underlying: str, expiry: date | None) -> OptionChain:
        return await asyncio.to_thread(self._load, underlying, expiry)

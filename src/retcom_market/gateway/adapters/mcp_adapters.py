"""Adapters over external MCP servers. Each maps one allowlisted tool's output into the normalized
models; anything that does not fit is rejected, never guessed.

All three providers ship ``enabled = false`` (``defaults/providers.toml``). ``nse_mcp`` has no
adapter: its tools are unknown until its page is read and its terms allow automated use.

Tool output is untrusted text (prompt §24): only typed fields are copied out; free text such as
filing titles is length-capped and flagged ``untrusted_text``.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

from retcom_market.gateway.interfaces import NoData, NotSupported, ProviderError
from retcom_market.gateway.mcp_client import McpConnection, ToolResult
from retcom_market.gateway.models import (
    Bar,
    BarSeries,
    Category,
    FundamentalPeriod,
    InstrumentRef,
    NewsItem,
    Provenance,
    Quote,
    fingerprint,
    missing,
    status_for,
)
from retcom_market.gateway.spec import ProviderSpec

IST = ZoneInfo("Asia/Kolkata")
RANGES = ((31, "1mo"), (93, "3mo"), (186, "6mo"), (366, "1y"), (731, "2y"), (1827, "5y"))


def _dec(v: Any) -> Decimal | None:
    if v is None or isinstance(v, bool):
        return None
    try:
        d = Decimal(str(v))
    except InvalidOperation:
        return None
    return d if d.is_finite() else None


def _range_for(days: int) -> str:
    return next((r for lim, r in RANGES if days <= lim), "10y")


@dataclass
class McpAdapter:
    """Keeps one connection open (a stdio server is a child process) and discovers once."""

    spec: ProviderSpec
    server: Any = None  # tests: an in-process MCPServer
    now: Callable[[], datetime] = lambda: datetime.now(UTC)
    _conn: McpConnection | None = None
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    @property
    def name(self) -> str:
        return self.spec.name

    def categories(self) -> frozenset[Category]:
        return frozenset(self.spec.categories)

    async def connection(self) -> McpConnection:
        async with self._lock:
            if self._conn is None:
                c = McpConnection(self.spec, server=self.server)
                await c.__aenter__()
                try:
                    await c.discover()
                except BaseException:
                    await c.__aexit__(None, None, None)
                    raise
                self._conn = c
            return self._conn

    async def aclose(self) -> None:
        async with self._lock:
            if self._conn is not None:
                await self._conn.__aexit__(None, None, None)
                self._conn = None

    async def health(self) -> dict[str, object]:
        c = await self.connection()
        d = c.discovery
        return {
            "tools": len(d.tools) if d else 0,
            "callable": c.callable_tools(),
            "schema_sha256": d.sha256 if d else None,
            "drift": bool(d and d.drift),
        }

    async def tool(self, category: Category, args: dict[str, Any]) -> ToolResult:
        m = self.spec.mcp
        tool = m.tool_for.get(category) if m else None
        if tool is None:
            raise NotSupported(self.name, f"no tool mapped for {category}")
        r = await (await self.connection()).call(tool, args)
        if isinstance(r.data, str) and r.data.startswith("Error:"):
            raise NoData(self.name, "tool reported no data")
        if not isinstance(r.data, dict):
            raise ProviderError(self.name, "invalid_output", "expected a JSON object")
        return r

    def prov(self, tool: str, freshness: str, **kw: Any) -> Provenance:
        return Provenance(
            provider=self.name,
            tool=tool,
            retrieved_at=self.now(),
            freshness=freshness,  # type: ignore[arg-type]
            untrusted_text=True,
            **kw,
        )


class TradeMcp(McpAdapter):
    """TradeMCP (Yahoo underneath, delayed). Tools are called with ``response_format=json``."""

    async def quote(self, ref: InstrumentRef) -> Quote:
        if ref.exchange not in ("NSE", "BSE"):
            raise NotSupported(self.name, ref.exchange)
        r = await self.tool(
            "quote", {"symbol": ref.symbol, "exchange": ref.exchange, "response_format": "json"}
        )
        d = r.data
        ltp = _dec(d.get("price"))
        if ltp is None or ltp <= 0:
            raise NoData(self.name, "no price")
        if d.get("currency", "INR") != "INR":
            raise ProviderError(self.name, "invalid_output", "currency is not INR")
        ts_raw = d.get("last_traded_at")  # "YYYY-MM-DD HH:MM UTC"
        try:
            ts = datetime.strptime(str(ts_raw), "%Y-%m-%d %H:%M UTC").replace(tzinfo=UTC)
        except ValueError as e:
            raise ProviderError(self.name, "invalid_output", "no quote time") from e
        o, h, lo, pc = (_dec(d.get(k)) for k in ("open", "day_high", "day_low", "previous_close"))
        vol = d.get("volume")
        miss = missing(open=o, high=h, low=lo, prev_close=pc, volume=vol, bid=None, ask=None)
        isin = d.get("isin")
        return Quote(
            instrument=ref.model_copy(
                update={"isin": isin} if isinstance(isin, str) and len(isin) == 12 else {}
            ),
            ts=ts,
            ltp=ltp,
            open=o,
            high=h,
            low=lo,
            prev_close=pc,
            volume=int(vol) if isinstance(vol, int) and vol >= 0 else None,
            prov=self.prov(
                r.tool,
                "delayed",
                source_ts=ts,
                missing_fields=miss,
                validation_status=status_for(miss, ()),
            ),
        )

    async def bars(self, ref: InstrumentRef, interval: str, start: date, end: date) -> BarSeries:
        if interval != "1d":
            raise NotSupported(self.name, f"interval {interval}")
        days = (self.now().date() - start).days + 1
        r = await self.tool(
            "bars_1d",
            {
                "symbol": ref.symbol,
                "exchange": ref.exchange,
                "range": _range_for(days),
                "interval": "1d",
                "limit": 500,
                "response_format": "json",
            },
        )
        rows = r.data.get("candles")
        if not isinstance(rows, list):
            raise ProviderError(self.name, "invalid_output", "no candles list")
        bars = []
        for c in sorted(rows, key=lambda x: str(x.get("date")) if isinstance(x, dict) else ""):
            if not isinstance(c, dict):
                raise ProviderError(self.name, "invalid_output", "candle is not an object")
            day = date.fromisoformat(str(c.get("date")))
            if not start <= day <= end:
                continue
            bars.append(
                Bar(
                    # Yahoo stamps a daily bar with the session's UTC date; kept as 00:00 UTC
                    ts=datetime(day.year, day.month, day.day, tzinfo=UTC),
                    interval="1d",
                    open=_dec(c.get("open")),  # type: ignore[arg-type]  # validated by Bar
                    high=_dec(c.get("high")),  # type: ignore[arg-type]
                    low=_dec(c.get("low")),  # type: ignore[arg-type]
                    close=_dec(c.get("close")),  # type: ignore[arg-type]
                    volume=int(c.get("volume") or 0),
                    adjusted="unknown",
                )
            )
        if not bars:
            raise NoData(self.name, "no bars in range")
        return BarSeries(
            instrument=ref,
            interval="1d",
            bars=tuple(bars),
            prov=self.prov(r.tool, "eod", source_ts=bars[-1].ts),
        )

    async def fundamentals(self, symbol: str) -> list[FundamentalPeriod]:
        r = await self.tool(
            "fundamentals",
            {"symbol": symbol, "period": "annual", "years": 10, "response_format": "json"},
        )
        d = r.data
        if d.get("period_type") != "annual":
            raise ProviderError(self.name, "invalid_output", "period type not annual")
        inc, bal, cf = (d.get(k) or {} for k in ("income_statement", "balance_sheet", "cash_flow"))

        def at(block: dict[str, Any], key: str, p: str) -> Decimal | None:
            row = block.get(key)
            return _dec(row.get(p)) if isinstance(row, dict) else None

        out = []
        for p in d.get("periods") or []:
            try:
                end = date.fromisoformat(str(p))
            except ValueError as e:
                raise ProviderError(self.name, "invalid_output", "bad period date") from e
            rev, pat = at(inc, "revenue", p), at(inc, "net_income", p)
            eq, debt = at(bal, "shareholders_equity", p), at(bal, "total_debt", p)
            metrics: dict[str, Decimal | None] = {
                "revenue": rev,
                "operating_income": at(inc, "operating_income", p),
                "ebitda": at(inc, "ebitda", p),
                "net_profit": pat,
                "eps": at(inc, "eps_diluted", p),
                "cash_from_operations": at(cf, "operating_cash_flow", p),
                "free_cash_flow": at(cf, "free_cash_flow", p),
                "debt_to_equity": (debt / eq).quantize(Decimal("0.0001"))
                if debt is not None and eq
                else None,
            }
            miss = tuple(k for k, v in metrics.items() if v is None)
            out.append(
                FundamentalPeriod(
                    symbol=symbol.strip().upper(),
                    period_end=end,
                    period_type="Y",
                    basis="unknown",
                    filed_on=None,  # Yahoo gives no filing date: not point-in-time safe
                    unit="mixed",  # amounts in INR, EPS in INR/share, ratio as a fraction
                    metrics=metrics,
                    prov=self.prov(
                        r.tool,
                        "snapshot",
                        missing_fields=miss,
                        validation_status=status_for(miss, ("revenue", "net_profit")),
                    ),
                )
            )
        if not out:
            raise NoData(self.name, "no periods")
        return out


# Hosts we accept as the exchange's own filing archive. Anything else (including the look-alike
# ``*.nseindia.in`` hosts seen in MarketPing's ``source_url`` on 2026-12-18) is not "official".
OFFICIAL_HOSTS = frozenset(
    {"nsearchives.nseindia.com", "www.nseindia.com", "archives.nseindia.com", "www.bseindia.com"}
)
_IMPORTANCE = {
    "critical": "high",
    "high": "high",
    "medium": "medium",
    "low": "low",
    "minimal": "low",
}


def _host(url: object) -> str:
    return urlparse(url).netloc.lower() if isinstance(url, str) else ""


def _https(url: object) -> str | None:
    return url if isinstance(url, str) and url.startswith("https://") and _host(url) else None


def parse_announced(raw: object) -> datetime | None:
    """MarketPing's ``announced``: ``"16 Dec 2026, 20:56 IST"`` (ISO with offset also accepted)."""
    s = str(raw or "").strip()
    try:
        if s.endswith(" IST"):
            return datetime.strptime(s[:-4], "%d %b %Y, %H:%M").replace(tzinfo=IST)
        d = datetime.fromisoformat(s)
    except ValueError:
        return None
    return d if d.tzinfo else None


class MarketPing(McpAdapter):
    """MarketPing filings (``recent_alerts``). Terms: personal use, no copying or redistribution,
    so only the citation is kept: subject line, link, time. Its AI labels (sentiment, summary)
    are not copied; its category and importance are kept as hints only."""

    async def filings(self, symbol: str | None, since: datetime, limit: int) -> list[NewsItem]:
        # recent_alerts(company?, days?) per the discovered schema (2026-12-18)
        args: dict[str, Any] = {"days": max(1, min(365, (self.now() - since).days + 1))}
        if symbol:
            args["company"] = symbol.strip().upper()
        r = await self.tool("filings", args)
        rows = r.data.get("alerts")
        if not isinstance(rows, list):
            raise ProviderError(self.name, "invalid_output", "no alerts list")
        out = []
        for a in rows:
            if not isinstance(a, dict):
                continue
            title = str(a.get("subject") or "").strip()
            when = parse_announced(a.get("announced"))
            if not title or when is None or when < since:
                continue
            src = _https(a.get("source_url"))
            official = src is not None and _host(src) in OFFICIAL_HOSTS
            url = src if official else _https(a.get("url"))
            cat = a.get("ai_category")
            out.append(
                NewsItem(
                    kind="filing",
                    title=title[:400],
                    publisher="NSE/BSE filing via MarketPing",
                    url=url,
                    published_at=when.astimezone(UTC),
                    symbols=(symbol.strip().upper(),) if symbol else (),
                    event_class=str(cat)[:40] if isinstance(cat, str) and cat else None,
                    importance=_IMPORTANCE.get(str(a.get("importance")), "unknown"),  # type: ignore[arg-type]
                    credibility="official" if official else "aggregator",
                    fact_or_opinion="fact",
                    fingerprint=fingerprint(title, "marketping", when),
                    prov=self.prov(r.tool, "delayed", source_url=url, source_ts=when),
                )
            )
        if not out:
            raise NoData(self.name, "no filings")
        return out[:limit]


def build(spec: ProviderSpec, server: Any = None) -> McpAdapter | None:
    """The adapter for an MCP provider, or None when there is none (``nse_mcp``, excluded)."""
    if spec.verification == "excluded":
        return None
    cls = {"trademcp": TradeMcp, "marketping": MarketPing}.get(spec.name)
    return cls(spec, server=server) if cls else None

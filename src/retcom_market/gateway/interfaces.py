"""Provider interfaces (prompt §4). MCP adapters and direct adapters implement the same Protocols,
so the gateway can fall back from one to another without the caller knowing which served it."""

from __future__ import annotations

from datetime import date, datetime
from typing import Protocol, runtime_checkable

from retcom_market.gateway.models import (
    BarSeries,
    Category,
    Flows,
    FundamentalPeriod,
    InstrumentRef,
    NewsItem,
    OptionChain,
    Quote,
)


class ProviderError(Exception):
    """Structured provider failure. ``code`` is stable and safe to show; ``detail`` never holds
    secrets or raw payloads."""

    def __init__(self, provider: str, code: str, detail: str = "", *, retryable: bool = False):
        super().__init__(f"{provider}: {code}{f' ({detail})' if detail else ''}")
        self.provider = provider
        self.code = code
        self.detail = detail
        self.retryable = retryable


class NotSupported(ProviderError):
    def __init__(self, provider: str, what: str) -> None:
        super().__init__(provider, "not_supported", what)


class NoData(ProviderError):
    def __init__(self, provider: str, what: str) -> None:
        super().__init__(provider, "no_data", what)


@runtime_checkable
class Provider(Protocol):
    @property
    def name(self) -> str: ...

    def categories(self) -> frozenset[Category]: ...

    async def health(self) -> dict[str, object]:
        """Cheap liveness check; raises ProviderError when the provider cannot serve."""
        ...


@runtime_checkable
class MarketDataProvider(Provider, Protocol):
    async def quote(self, ref: InstrumentRef) -> Quote: ...


@runtime_checkable
class HistoricalDataProvider(Provider, Protocol):
    async def bars(
        self, ref: InstrumentRef, interval: str, start: date, end: date
    ) -> BarSeries: ...


@runtime_checkable
class FundamentalDataProvider(Provider, Protocol):
    async def fundamentals(self, symbol: str) -> list[FundamentalPeriod]: ...


@runtime_checkable
class NewsDataProvider(Provider, Protocol):
    async def news(self, symbol: str | None, since: datetime, limit: int) -> list[NewsItem]: ...


@runtime_checkable
class CorporateFilingsProvider(Provider, Protocol):
    async def filings(self, symbol: str | None, since: datetime, limit: int) -> list[NewsItem]: ...


@runtime_checkable
class OptionDataProvider(Provider, Protocol):
    async def chain(self, underlying: str, expiry: date | None) -> OptionChain: ...


@runtime_checkable
class FlowsProvider(Provider, Protocol):
    async def flows(self, since: date) -> list[Flows]: ...


# Which interface method serves a category (used by the registry's fallback).
METHOD_FOR: dict[Category, str] = {
    "quote": "quote",
    "bars_1d": "bars",
    "bars_1m": "bars",
    "fundamentals": "fundamentals",
    "news": "news",
    "filings": "filings",
    "option_chain": "chain",
    "flows": "flows",
}

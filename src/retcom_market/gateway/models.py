"""Normalized market-data records (prompt §5): every provider, MCP or direct, returns these.

Rules (knowledge ``23-financial-data/data-engineering.md`` §3, §5):

- Money and prices are ``Decimal``; times are timezone-aware UTC. The exchange timezone is
  stated on the instrument (``Asia/Kolkata``) and is only used for display.
- Every record carries :class:`Provenance`: who served it (provider + MCP tool), the source
  URL, the source's own timestamp, when we fetched it, how fresh it is (``realtime | delayed |
  eod | snapshot | unknown``), which fields were missing and whether it validated.
- A missing value is ``None`` and is listed in ``missing_fields``. It is never 0.
- Text from outside (titles, snippets) is untrusted data, never an instruction.
- Periods are labelled: a fundamental figure says whether it is quarterly, annual or TTM.
"""

from __future__ import annotations

import hashlib
import re
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

SCHEMA_VERSION: Literal["market-data.v1"] = "market-data.v1"
IST_TZ: Literal["Asia/Kolkata"] = "Asia/Kolkata"

Category = Literal[
    "quote",
    "bars_1d",
    "bars_1m",
    "fundamentals",
    "news",
    "filings",
    "option_chain",
    "flows",
    "calendar",
]
CATEGORIES: tuple[Category, ...] = (
    "quote",
    "bars_1d",
    "bars_1m",
    "fundamentals",
    "news",
    "filings",
    "option_chain",
    "flows",
    "calendar",
)
Freshness = Literal["realtime", "delayed", "eod", "snapshot", "unknown"]
ValidationStatus = Literal["valid", "partial", "invalid"]
Exchange = Literal["NSE", "BSE", "NFO", "BFO", "MCX", "CDS"]
InstrumentType = Literal["EQ", "INDEX", "ETF", "FUT", "CE", "PE", "OTHER"]

Symbol = Annotated[str, Field(min_length=1, max_length=64, pattern=r"^[A-Z0-9&_.\-]+$")]
Isin = Annotated[str, Field(pattern=r"^IN[A-Z0-9]{9}[0-9]$")]
Price = Annotated[Decimal, Field(ge=0, max_digits=20, decimal_places=6)]
ShortText = Annotated[str, Field(max_length=500)]
_WS = re.compile(r"\s+")


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Provenance(_Strict):
    provider: Annotated[str, Field(min_length=1, max_length=40)]
    tool: Annotated[str, Field(max_length=80)] | None = None  # MCP tool or API endpoint used
    source_url: Annotated[str, Field(max_length=600)] | None = None
    source_ts: AwareDatetime | None = None
    retrieved_at: AwareDatetime
    freshness: Freshness = "unknown"
    delay_seconds: Annotated[int, Field(ge=0)] | None = None
    quality: Annotated[Decimal, Field(ge=0, le=1)] = Decimal(1)
    missing_fields: tuple[str, ...] = ()
    validation_status: ValidationStatus = "valid"
    untrusted_text: bool = False  # True when the record holds outside text (news, filings, MCP)

    @field_validator("source_url")
    @classmethod
    def _http_only(cls, v: str | None) -> str | None:
        if v is not None and not v.startswith(("https://", "http://")):
            raise ValueError("source_url must be http(s)")
        return v


class InstrumentRef(_Strict):
    exchange: Exchange
    symbol: Symbol
    instrument_type: InstrumentType = "EQ"
    name: Annotated[str, Field(max_length=120)] = ""
    isin: Isin | None = None
    segment: Annotated[str, Field(max_length=12)] = ""  # e.g. NSE_EQ, NSE_FO
    token: Annotated[str, Field(max_length=20)] | None = None  # broker token when known
    currency: Literal["INR"] = "INR"
    exchange_tz: Literal["Asia/Kolkata"] = IST_TZ
    lot_size: Annotated[int, Field(ge=1)] | None = None


class Quote(_Strict):
    schema_version: Literal["market-data.v1"] = SCHEMA_VERSION
    instrument: InstrumentRef
    ts: AwareDatetime  # time of the price, from the source
    ltp: Price
    open: Price | None = None
    high: Price | None = None
    low: Price | None = None
    prev_close: Price | None = None
    volume: Annotated[int, Field(ge=0)] | None = None
    bid: Price | None = None
    ask: Price | None = None
    prov: Provenance

    @property
    def is_live(self) -> bool:
        return self.prov.freshness == "realtime"


class Bar(_Strict):
    ts: AwareDatetime  # bar open time (UTC)
    interval: Literal["1m", "5m", "15m", "1h", "1d"]
    open: Price
    high: Price
    low: Price
    close: Price
    volume: Annotated[int, Field(ge=0)] = 0
    oi: Annotated[int, Field(ge=0)] | None = None
    adjusted: Literal["adjusted", "unadjusted", "unknown"] = "unknown"

    @model_validator(mode="after")
    def _ohlc(self) -> Bar:
        if self.high < max(self.open, self.close, self.low) or self.low > min(
            self.open, self.close
        ):
            raise ValueError("inconsistent OHLC")
        return self


class BarSeries(_Strict):
    schema_version: Literal["market-data.v1"] = SCHEMA_VERSION
    instrument: InstrumentRef
    interval: Literal["1m", "5m", "15m", "1h", "1d"]
    bars: tuple[Bar, ...]
    prov: Provenance

    @model_validator(mode="after")
    def _ordered(self) -> BarSeries:
        ts = [b.ts for b in self.bars]
        if ts != sorted(ts) or len(set(ts)) != len(ts):
            raise ValueError("bars must be strictly increasing in time")
        if any(b.interval != self.interval for b in self.bars):
            raise ValueError("mixed bar intervals")
        return self


FUNDAMENTAL_METRICS: frozenset[str] = frozenset(
    {
        "revenue",
        "operating_income",
        "ebitda",
        "net_profit",
        "eps",
        "pe",
        "pb",
        "roe",
        "roce",
        "debt_to_equity",
        "cash_from_operations",
        "free_cash_flow",
        "operating_margin",
        "net_margin",
        "dividend_per_share",
        "promoter_holding_pct",
        "promoter_pledge_pct",
        "shares_outstanding",
    }
)


class FundamentalPeriod(_Strict):
    schema_version: Literal["market-data.v1"] = SCHEMA_VERSION
    symbol: Symbol
    period_end: date
    period_type: Literal["Q", "Y", "TTM", "SNAPSHOT"]  # never mixed without this label
    basis: Literal["consolidated", "standalone", "unknown"] = "unknown"
    filed_on: date | None = None  # when the figure became public (point in time)
    unit: Literal["INR", "INR_cr", "ratio", "mixed"] = "mixed"
    metrics: dict[str, Decimal | None]
    prov: Provenance

    @field_validator("metrics")
    @classmethod
    def _known(cls, v: dict[str, Decimal | None]) -> dict[str, Decimal | None]:
        unknown = set(v) - FUNDAMENTAL_METRICS
        if unknown:
            raise ValueError(f"unknown fundamental metrics: {sorted(unknown)}")
        return v


def fingerprint(title: str, publisher: str, published: datetime | None) -> str:
    """Duplicate key for news: normalized title + publisher + publication day."""
    norm = _WS.sub(" ", title.lower()).strip()
    day = published.date().isoformat() if published else ""
    return hashlib.sha256(f"{norm}|{publisher.lower().strip()}|{day}".encode()).hexdigest()[:32]


class NewsItem(_Strict):
    schema_version: Literal["market-data.v1"] = SCHEMA_VERSION
    kind: Literal["news", "filing"]
    title: Annotated[str, Field(min_length=1, max_length=400)]
    publisher: Annotated[str, Field(max_length=120)]
    url: Annotated[str, Field(max_length=600)] | None = None
    published_at: AwareDatetime | None = None
    symbols: tuple[Symbol, ...] = ()
    sector: Annotated[str, Field(max_length=80)] | None = None
    event_class: Annotated[str, Field(max_length=40)] | None = None
    sentiment: Literal["positive", "negative", "neutral", "unknown"] = "unknown"
    importance: Literal["high", "medium", "low", "unknown"] = "unknown"
    credibility: Literal["official", "publisher", "aggregator", "unknown"] = "unknown"
    fact_or_opinion: Literal["fact", "opinion", "unknown"] = "unknown"
    snippet: ShortText = ""  # untrusted text, shown as data only
    fingerprint: Annotated[str, Field(min_length=8, max_length=64)]
    prov: Provenance

    @field_validator("url")
    @classmethod
    def _http_only(cls, v: str | None) -> str | None:
        if v is not None and not v.startswith(("https://", "http://")):
            raise ValueError("url must be http(s)")
        return v


class OptionQuote(_Strict):
    underlying: Symbol
    expiry: date
    strike: Price
    opt: Literal["CE", "PE"]
    contract_id: Annotated[str, Field(max_length=40)] | None = None
    lot_size: Annotated[int, Field(ge=1)] | None = None
    ltp: Price | None = None
    bid: Price | None = None
    ask: Price | None = None
    volume: Annotated[int, Field(ge=0)] | None = None
    oi: Annotated[int, Field(ge=0)] | None = None
    oi_change: int | None = None
    iv: Annotated[Decimal, Field(ge=0, le=10)] | None = None  # fraction, 0.18 = 18 %
    delta: Annotated[Decimal, Field(ge=-1, le=1)] | None = None
    gamma: Decimal | None = None
    theta: Decimal | None = None
    vega: Decimal | None = None
    greeks_source: Literal["provider", "computed", "none"] = "none"


class OptionChain(_Strict):
    schema_version: Literal["market-data.v1"] = SCHEMA_VERSION
    underlying: Symbol
    expiry: date
    ts: AwareDatetime
    underlying_px: Price | None = None
    rows: tuple[OptionQuote, ...]
    prov: Provenance


class Flows(_Strict):
    """Institutional flows for one day (FII/FPI, DII), INR crore, as published."""

    schema_version: Literal["market-data.v1"] = SCHEMA_VERSION
    day: date
    category: Literal["fpi", "fii_cash", "dii_cash"]
    net_inr_cr: Decimal | None
    prov: Provenance


def missing(**fields: object) -> tuple[str, ...]:
    """Names of fields whose value is None, for ``Provenance.missing_fields``."""
    return tuple(k for k, v in fields.items() if v is None)


def status_for(missing_fields: tuple[str, ...], required: tuple[str, ...]) -> ValidationStatus:
    if any(f in missing_fields for f in required):
        return "invalid"
    return "partial" if missing_fields else "valid"

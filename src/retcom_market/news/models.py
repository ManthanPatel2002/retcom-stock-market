"""Domain types for news items and calendar events (no DB code here)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from enum import StrEnum


class Region(StrEnum):
    IN = "IN"
    US = "US"
    GLOBAL = "GLOBAL"


class Impact(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"

    @property
    def rank(self) -> int:
        return {"high": 3, "medium": 2, "low": 1}[self.value]


class Category(StrEnum):
    MONETARY_POLICY = "monetary_policy"
    INFLATION = "inflation"
    JOBS = "jobs"
    GROWTH = "growth"
    FISCAL_BUDGET = "fiscal_budget"
    GEOPOLITICS = "geopolitics"
    ELECTIONS = "elections"
    GOVERNMENT_POLICY = "government_policy"
    REGULATION = "regulation"
    EARNINGS = "earnings"
    CORPORATE_ACTION = "corporate_action"
    MANAGEMENT_CHANGE = "management_change"
    M_AND_A = "m_and_a"
    CREDIT_RATING = "credit_rating"
    ORDER_WIN = "order_win"
    COMMODITIES = "commodities"
    FX_RATES = "fx_rates"
    MARKETS_GENERAL = "markets_general"


class EventStatus(StrEnum):
    TENTATIVE = "tentative"
    SCHEDULED = "scheduled"
    RELEASED = "released"


def _require_aware(name: str, value: datetime) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{name} must be timezone-aware")


@dataclass(frozen=True, slots=True)
class NewsItem:
    """A normalised item: headline, plain-text summary, link and metadata only."""

    source_key: str
    external_id: str
    url: str
    url_hash: str
    title: str
    summary: str
    published_at: datetime
    published_estimated: bool
    fetched_at: datetime
    region: Region
    tier: int
    raw_categories: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _require_aware("published_at", self.published_at)
        _require_aware("fetched_at", self.fetched_at)
        if not 1 <= self.tier <= 5:
            raise ValueError("tier must be 1..5")


@dataclass(frozen=True, slots=True)
class Tags:
    categories: tuple[Category, ...]
    impact: Impact
    impact_reason: str
    sectors: tuple[str, ...] = ()
    symbols: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class TaggedItem:
    item: NewsItem
    tags: Tags


@dataclass(frozen=True, slots=True)
class CalendarEventIn:
    event_key: str
    title: str
    country: str
    category: Category
    impact: Impact
    scheduled_at: datetime
    status: EventStatus
    source: str
    source_url: str
    period: str | None = None
    unit: str | None = None
    consensus: Decimal | None = None
    actual: Decimal | None = None
    previous: Decimal | None = None
    note: str | None = None

    def __post_init__(self) -> None:
        _require_aware("scheduled_at", self.scheduled_at)
        for name in ("consensus", "actual", "previous"):
            value = getattr(self, name)
            if value is not None and not isinstance(value, Decimal):
                raise TypeError(f"{name} must be Decimal")


@dataclass(frozen=True, slots=True)
class HighEvent:
    """A high-impact calendar event used by the impact rules."""

    event_key: str
    category: Category
    scheduled_at: datetime


@dataclass(frozen=True, slots=True)
class FetchStats:
    fetched: int = 0
    new: int = 0
    duplicates: int = 0
    invalid: int = 0
    stale: int = 0
    not_modified: bool = False
    errors: tuple[str, ...] = field(default_factory=tuple)

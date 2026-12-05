"""Read API for other code (backend, future advisor agent). Returns frozen dataclasses.

Every record keeps the original URL, source, tier, published and fetched time (UTC), as the
impact playbook requires: an agent must cite these, never a summary alone.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, time, timedelta
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from retcom_market.news import db
from retcom_market.news.models import Category, Impact, Region
from retcom_market.news.tagging import SECTOR_KEYWORDS

IST = ZoneInfo("Asia/Kolkata")
MAX_LIMIT = 500
INDIA_CLOSE = time(15, 30)
_SYMBOL = re.compile(r"^(?:(NSE|BSE):)?([A-Z0-9&\-]{1,20})$")


@dataclass(frozen=True, slots=True)
class NewsRecord:
    id: int
    title: str
    summary: str
    url: str
    source: str
    tier: int
    region: str
    published_at: datetime
    published_estimated: bool
    fetched_at: datetime
    categories: tuple[str, ...]
    impact: str
    impact_reason: str
    sectors: tuple[str, ...]
    symbols: tuple[str, ...]
    duplicate_of: int | None

    def to_dict(self) -> dict[str, Any]:
        return _jsonable(asdict(self))


@dataclass(frozen=True, slots=True)
class EventRecord:
    event_key: str
    title: str
    country: str
    category: str
    impact: str
    scheduled_at: datetime
    status: str
    period: str | None
    unit: str | None
    consensus: Decimal | None
    actual: Decimal | None
    previous: Decimal | None
    source_url: str
    note: str | None

    def to_dict(self) -> dict[str, Any]:
        return _jsonable(asdict(self))


@dataclass(frozen=True, slots=True)
class SourceHealth:
    key: str
    enabled: bool
    tier: int
    interval_s: int
    last_success_at: datetime | None
    last_error_at: datetime | None
    last_error: str | None
    consecutive_failures: int

    def to_dict(self) -> dict[str, Any]:
        return _jsonable(asdict(self))


@dataclass(frozen=True, slots=True)
class Digest:
    """What happened since the last Indian close, for the 08:00 IST morning check."""

    since: datetime
    until: datetime
    high: tuple[NewsRecord, ...]
    medium: tuple[NewsRecord, ...]
    low_count: int
    upcoming: tuple[EventRecord, ...]
    released: tuple[EventRecord, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "since": self.since.isoformat(),
            "until": self.until.isoformat(),
            "high": [r.to_dict() for r in self.high],
            "medium": [r.to_dict() for r in self.medium],
            "low_count": self.low_count,
            "upcoming": [e.to_dict() for e in self.upcoming],
            "released": [e.to_dict() for e in self.released],
        }


def _jsonable(data: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in data.items():
        if isinstance(v, datetime):
            out[k] = v.isoformat()
        elif isinstance(v, Decimal):
            out[k] = str(v)
        elif isinstance(v, tuple):
            out[k] = list(v)
        else:
            out[k] = v
    return out


def normalize_symbol(symbol: str) -> str:
    m = _SYMBOL.match(symbol.strip().upper())
    if not m:
        raise ValueError("invalid symbol")
    return f"{m.group(1) or 'NSE'}:{m.group(2)}"


def _to_record(row: db.Item, source_key: str) -> NewsRecord:
    return NewsRecord(
        id=row.id,
        title=row.title,
        summary=row.summary,
        url=row.url,
        source=source_key,
        tier=row.tier,
        region=row.region,
        published_at=row.published_at,
        published_estimated=row.published_estimated,
        fetched_at=row.fetched_at,
        categories=tuple(row.categories),
        impact=row.impact,
        impact_reason=row.impact_reason,
        sectors=tuple(row.sectors),
        symbols=tuple(row.symbols),
        duplicate_of=row.duplicate_of,
    )


def _impacts_at_least(min_impact: Impact) -> list[str]:
    return [i.value for i in Impact if i.rank >= min_impact.rank]


def latest_news(
    session: Session,
    *,
    impact: Impact | None = None,
    min_impact: Impact | None = None,
    region: Region | None = None,
    symbol: str | None = None,
    sector: str | None = None,
    category: Category | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
    limit: int = 50,
    include_duplicates: bool = False,
) -> list[NewsRecord]:
    """Newest first. Filters combine with AND. Inputs are validated; SQL is parameterised."""
    if not 1 <= limit <= MAX_LIMIT:
        raise ValueError(f"limit must be 1..{MAX_LIMIT}")
    if sector is not None and sector not in SECTOR_KEYWORDS:
        raise ValueError("unknown sector")
    for name, value in (("since", since), ("until", until)):
        if value is not None and value.tzinfo is None:
            raise ValueError(f"{name} must be timezone-aware")
    stmt = select(db.Item, db.Source.key).join(db.Source, db.Source.id == db.Item.source_id)
    if impact is not None:
        stmt = stmt.where(db.Item.impact == impact.value)
    if min_impact is not None:
        stmt = stmt.where(db.Item.impact.in_(_impacts_at_least(min_impact)))
    if region is not None:
        stmt = stmt.where(db.Item.region == region.value)
    if symbol is not None:
        stmt = stmt.where(db.Item.symbols.contains([normalize_symbol(symbol)]))
    if sector is not None:
        stmt = stmt.where(db.Item.sectors.contains([sector]))
    if category is not None:
        stmt = stmt.where(db.Item.categories.contains([category.value]))
    if since is not None:
        stmt = stmt.where(db.Item.published_at >= since)
    if until is not None:
        stmt = stmt.where(db.Item.published_at < until)
    if not include_duplicates:
        stmt = stmt.where(db.Item.duplicate_of.is_(None))
    stmt = stmt.order_by(db.Item.published_at.desc(), db.Item.id.desc()).limit(limit)
    return [_to_record(item, key) for item, key in session.execute(stmt).all()]


def _event(row: db.CalendarEvent) -> EventRecord:
    return EventRecord(
        event_key=row.event_key,
        title=row.title,
        country=row.country,
        category=row.category,
        impact=row.impact,
        scheduled_at=row.scheduled_at,
        status=row.status,
        period=row.period,
        unit=row.unit,
        consensus=row.consensus,
        actual=row.actual,
        previous=row.previous,
        source_url=row.source_url,
        note=row.note,
    )


def upcoming_events(
    session: Session,
    *,
    days: int = 14,
    min_impact: Impact = Impact.HIGH,
    country: str | None = None,
    now: datetime | None = None,
) -> list[EventRecord]:
    if not 1 <= days <= 366:
        raise ValueError("days must be 1..366")
    if country is not None and country not in {"IN", "US", "GLOBAL"}:
        raise ValueError("country must be IN, US or GLOBAL")
    start = now or datetime.now(UTC)
    stmt = select(db.CalendarEvent).where(
        db.CalendarEvent.scheduled_at >= start,
        db.CalendarEvent.scheduled_at < start + timedelta(days=days),
        db.CalendarEvent.impact.in_(_impacts_at_least(min_impact)),
    )
    if country is not None:
        stmt = stmt.where(db.CalendarEvent.country == country)
    stmt = stmt.order_by(db.CalendarEvent.scheduled_at)
    return [_event(r) for r in session.scalars(stmt).all()]


def released_events(session: Session, since: datetime, until: datetime) -> list[EventRecord]:
    stmt = (
        select(db.CalendarEvent)
        .where(db.CalendarEvent.scheduled_at >= since, db.CalendarEvent.scheduled_at < until)
        .order_by(db.CalendarEvent.scheduled_at)
    )
    return [_event(r) for r in session.scalars(stmt).all()]


def last_india_close(now: datetime) -> datetime:
    """15:30 IST of the previous weekday (holidays not considered: a superset is harmless)."""
    local = now.astimezone(IST)
    day = local.date() - timedelta(days=1)
    while day.weekday() >= 5:
        day -= timedelta(days=1)
    return datetime.combine(day, INDIA_CLOSE, tzinfo=IST).astimezone(UTC)


def overnight_digest(
    session: Session,
    *,
    now: datetime | None = None,
    since: datetime | None = None,
    max_items: int = 100,
) -> Digest:
    until = now or datetime.now(UTC)
    start = since or last_india_close(until)
    high = latest_news(session, impact=Impact.HIGH, since=start, until=until, limit=max_items)
    medium = latest_news(session, impact=Impact.MEDIUM, since=start, until=until, limit=max_items)
    low = latest_news(session, impact=Impact.LOW, since=start, until=until, limit=MAX_LIMIT)
    return Digest(
        since=start,
        until=until,
        high=tuple(high),
        medium=tuple(medium),
        low_count=len(low),
        upcoming=tuple(upcoming_events(session, days=2, min_impact=Impact.MEDIUM, now=until)),
        released=tuple(released_events(session, start, until)),
    )


def source_health(session: Session) -> list[SourceHealth]:
    rows = session.scalars(select(db.Source).order_by(db.Source.key)).all()
    return [
        SourceHealth(
            r.key,
            r.enabled,
            r.tier,
            r.interval_s,
            r.last_success_at,
            r.last_error_at,
            r.last_error,
            r.consecutive_failures,
        )
        for r in rows
    ]

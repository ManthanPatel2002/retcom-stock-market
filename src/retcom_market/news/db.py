"""SQLAlchemy 2 ORM models (PostgreSQL schema ``news``) and engine/session helpers."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Engine,
    ForeignKey,
    Identity,
    Index,
    Integer,
    MetaData,
    Numeric,
    SmallInteger,
    String,
    UniqueConstraint,
    create_engine,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from sqlalchemy.orm import Session as OrmSession

SCHEMA = "news"
IMPACTS = "('high','medium','low')"

metadata = MetaData(
    schema=SCHEMA,
    naming_convention={
        "ix": "ix_%(table_name)s_%(column_0_N_name)s",
        "uq": "uq_%(table_name)s_%(column_0_N_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        "pk": "pk_%(table_name)s",
    },
)


class Base(DeclarativeBase):
    metadata = metadata


TZ = DateTime(timezone=True)


class Source(Base):
    __tablename__ = "sources"

    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    key: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(16))
    url: Mapped[str] = mapped_column(String(500))
    region: Mapped[str] = mapped_column(String(8))
    tier: Mapped[int] = mapped_column(SmallInteger)
    interval_s: Mapped[int] = mapped_column(Integer)
    enabled: Mapped[bool] = mapped_column(Boolean)
    etag: Mapped[str | None] = mapped_column(String(500))
    last_modified: Mapped[str | None] = mapped_column(String(100))
    last_success_at: Mapped[datetime | None] = mapped_column(TZ)
    last_error_at: Mapped[datetime | None] = mapped_column(TZ)
    last_error: Mapped[str | None] = mapped_column(String(64))
    consecutive_failures: Mapped[int] = mapped_column(Integer, server_default="0")
    updated_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())


class Item(Base):
    __tablename__ = "items"
    __table_args__ = (
        UniqueConstraint("source_id", "external_id"),
        CheckConstraint(f"impact IN {IMPACTS}", name="impact"),
        Index("ix_items_published_at", "published_at"),
        Index("ix_items_impact_published_at", "impact", "published_at"),
        Index("ix_items_symbols", "symbols", postgresql_using="gin"),
        Index("ix_items_sectors", "sectors", postgresql_using="gin"),
        Index("ix_items_categories", "categories", postgresql_using="gin"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id", ondelete="CASCADE"))
    external_id: Mapped[str] = mapped_column(String(500))
    url: Mapped[str] = mapped_column(String(2000))
    url_hash: Mapped[str] = mapped_column(String(64), unique=True)
    title: Mapped[str] = mapped_column(String(500))
    summary: Mapped[str] = mapped_column(String(2000))
    published_at: Mapped[datetime] = mapped_column(TZ)
    published_estimated: Mapped[bool] = mapped_column(Boolean)
    fetched_at: Mapped[datetime] = mapped_column(TZ)
    region: Mapped[str] = mapped_column(String(8))
    tier: Mapped[int] = mapped_column(SmallInteger)
    raw_categories: Mapped[list[str]] = mapped_column(ARRAY(String(200)))
    categories: Mapped[list[str]] = mapped_column(ARRAY(String(32)))
    impact: Mapped[str] = mapped_column(String(8))
    impact_reason: Mapped[str] = mapped_column(String(200))
    sectors: Mapped[list[str]] = mapped_column(ARRAY(String(32)))
    symbols: Mapped[list[str]] = mapped_column(ARRAY(String(40)))
    duplicate_of: Mapped[int | None] = mapped_column(
        ForeignKey("items.id", ondelete="SET NULL"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())


class RawItem(Base):
    __tablename__ = "raw_items"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id", ondelete="CASCADE"))
    external_id: Mapped[str] = mapped_column(String(500))
    fetched_at: Mapped[datetime] = mapped_column(TZ, index=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)


class FetchRun(Base):
    __tablename__ = "fetch_runs"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    source_key: Mapped[str] = mapped_column(String(64), index=True)
    started_at: Mapped[datetime] = mapped_column(TZ, index=True)
    duration_ms: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16))
    fetched: Mapped[int] = mapped_column(Integer)
    new: Mapped[int] = mapped_column(Integer)
    duplicates: Mapped[int] = mapped_column(Integer)
    invalid: Mapped[int] = mapped_column(Integer)
    error_type: Mapped[str | None] = mapped_column(String(64))


class CalendarEvent(Base):
    __tablename__ = "calendar_events"
    __table_args__ = (
        UniqueConstraint("event_key", "scheduled_at"),
        CheckConstraint(f"impact IN {IMPACTS}", name="impact"),
        CheckConstraint("status IN ('tentative','scheduled','released')", name="status"),
        Index("ix_calendar_events_impact_scheduled_at", "impact", "scheduled_at"),
    )

    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    event_key: Mapped[str] = mapped_column(String(40))
    title: Mapped[str] = mapped_column(String(300))
    country: Mapped[str] = mapped_column(String(8))
    category: Mapped[str] = mapped_column(String(32))
    impact: Mapped[str] = mapped_column(String(8))
    scheduled_at: Mapped[datetime] = mapped_column(TZ, index=True)
    period: Mapped[str | None] = mapped_column(String(16))
    unit: Mapped[str | None] = mapped_column(String(16))
    consensus: Mapped[Decimal | None] = mapped_column(Numeric(18, 4))
    actual: Mapped[Decimal | None] = mapped_column(Numeric(18, 4))
    previous: Mapped[Decimal | None] = mapped_column(Numeric(18, 4))
    status: Mapped[str] = mapped_column(String(12))
    source: Mapped[str] = mapped_column(String(32))
    source_url: Mapped[str] = mapped_column(String(500))
    note: Mapped[str | None] = mapped_column(String(300))
    updated_at: Mapped[datetime] = mapped_column(TZ, server_default=func.now())


def make_engine(url: str) -> Engine:
    return create_engine(url, pool_pre_ping=True, pool_size=5, max_overflow=5)


def make_session_factory(engine: Engine) -> sessionmaker[OrmSession]:
    return sessionmaker(engine, expire_on_commit=False)

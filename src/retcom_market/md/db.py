"""PostgreSQL/TimescaleDB schema ``md``: instruments, candles (hypertables), option-chain snapshots
(our own F&O history, D6), and sync bookkeeping. Prices NUMERIC; times timestamptz (UTC)."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Index,
    Integer,
    MetaData,
    Numeric,
    SmallInteger,
    String,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

SCHEMA = "md"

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

TZ = DateTime(timezone=True)
PX = Numeric(18, 6)


class Base(DeclarativeBase):
    metadata = metadata


class Instrument(Base):
    __tablename__ = "instruments"

    token: Mapped[str] = mapped_column(String(20), primary_key=True)
    exchange: Mapped[str] = mapped_column(String(4), primary_key=True)
    kind: Mapped[str] = mapped_column(String(4), index=True)
    symbol: Mapped[str] = mapped_column(String(64), index=True)
    underlying: Mapped[str] = mapped_column(String(64), index=True)
    name: Mapped[str] = mapped_column(String(100), default="")
    lot_size: Mapped[int] = mapped_column(Integer)
    tick_size: Mapped[Decimal] = mapped_column(PX)
    expiry: Mapped[date | None] = mapped_column(Date, index=True)
    strike: Mapped[Decimal | None] = mapped_column(PX)
    multiplier: Mapped[Decimal] = mapped_column(PX, default=Decimal(1))
    settlement: Mapped[str] = mapped_column(String(10))
    underlying_token: Mapped[str | None] = mapped_column(String(20))
    is_index_underlying: Mapped[bool] = mapped_column(Boolean, default=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    updated_at: Mapped[datetime] = mapped_column(TZ)


class _CandleCols:
    token: Mapped[str] = mapped_column(String(20), primary_key=True)
    exchange: Mapped[str] = mapped_column(String(4), primary_key=True)
    ts: Mapped[datetime] = mapped_column(TZ, primary_key=True)
    open: Mapped[Decimal] = mapped_column(PX)
    high: Mapped[Decimal] = mapped_column(PX)
    low: Mapped[Decimal] = mapped_column(PX)
    close: Mapped[Decimal] = mapped_column(PX)
    volume: Mapped[int] = mapped_column(BigInteger, default=0)
    oi: Mapped[int] = mapped_column(BigInteger, default=0)
    source: Mapped[str] = mapped_column(String(8))  # live | hist
    gap: Mapped[bool] = mapped_column(Boolean, default=False)


class Candle1m(_CandleCols, Base):
    __tablename__ = "candles_1m"


class Candle1d(_CandleCols, Base):
    __tablename__ = "candles_1d"


class ChainSnapshot(Base):
    """One row per option per snapshot (every 1 min during market hours) - our own F&O history."""

    __tablename__ = "chain_snapshots"

    ts: Mapped[datetime] = mapped_column(TZ, primary_key=True)
    token: Mapped[str] = mapped_column(String(20), primary_key=True)
    underlying: Mapped[str] = mapped_column(String(64), index=True)
    expiry: Mapped[date] = mapped_column(Date)
    strike: Mapped[Decimal] = mapped_column(PX)
    opt: Mapped[str] = mapped_column(String(2))
    ltp: Mapped[Decimal] = mapped_column(PX)
    bid: Mapped[Decimal | None] = mapped_column(PX)
    ask: Mapped[Decimal | None] = mapped_column(PX)
    bid_qty: Mapped[int] = mapped_column(BigInteger, default=0)
    ask_qty: Mapped[int] = mapped_column(BigInteger, default=0)
    volume: Mapped[int] = mapped_column(BigInteger, default=0)
    oi: Mapped[int] = mapped_column(BigInteger, default=0)
    underlying_px: Mapped[Decimal | None] = mapped_column(PX)
    iv: Mapped[Decimal | None] = mapped_column(Numeric(10, 6))


class SyncState(Base):
    """Backfill progress per (token, interval): resumable downloads."""

    __tablename__ = "sync_state"

    token: Mapped[str] = mapped_column(String(20), primary_key=True)
    exchange: Mapped[str] = mapped_column(String(4), primary_key=True)
    interval: Mapped[str] = mapped_column(String(16), primary_key=True)
    done_until: Mapped[datetime | None] = mapped_column(TZ)
    failures: Mapped[int] = mapped_column(SmallInteger, default=0)
    updated_at: Mapped[datetime] = mapped_column(TZ)


class ProviderStatus(Base):
    """Data-gateway provider health (``gateway/registry.py``), one row per provider, upserted after
    each call. No payloads, no arguments, no secrets."""

    __tablename__ = "provider_status"

    provider: Mapped[str] = mapped_column(String(40), primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean)
    verification: Mapped[str] = mapped_column(String(12))
    state: Mapped[str] = mapped_column(String(12))
    successes: Mapped[int] = mapped_column(BigInteger, default=0)
    failures: Mapped[int] = mapped_column(BigInteger, default=0)
    reliability: Mapped[Decimal] = mapped_column(Numeric(6, 4))
    latency_ms: Mapped[Decimal | None] = mapped_column(Numeric(12, 3))
    breaker: Mapped[str] = mapped_column(String(10))
    last_success_at: Mapped[datetime | None] = mapped_column(TZ)
    last_failure_at: Mapped[datetime | None] = mapped_column(TZ)
    last_error_code: Mapped[str] = mapped_column(String(40), default="")
    quota_used: Mapped[int | None] = mapped_column(Integer)
    tools: Mapped[list[str]] = mapped_column(JSON, default=list)
    tools_sha256: Mapped[str] = mapped_column(String(64), default="")
    schema_drift: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(TZ)


class DataCoverage(Base):
    """What history we hold per symbol and category (``gateway/coverage.py``). Counts only: the
    report never claims data it has not counted."""

    __tablename__ = "data_coverage"
    __table_args__ = (Index("ix_data_coverage_category_status", "category", "status"),)

    symbol: Mapped[str] = mapped_column(String(64), primary_key=True)
    category: Mapped[str] = mapped_column(String(16), primary_key=True)
    source: Mapped[str] = mapped_column(String(40), primary_key=True)
    exchange: Mapped[str] = mapped_column(String(4))
    first_date: Mapped[date | None] = mapped_column(Date)
    last_date: Mapped[date | None] = mapped_column(Date)
    rows: Mapped[int] = mapped_column(Integer, default=0)
    expected: Mapped[int | None] = mapped_column(Integer)  # sessions in [first, last], if known
    gaps: Mapped[int | None] = mapped_column(Integer)
    years: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    status: Mapped[str] = mapped_column(String(12))  # ok | partial | stale | missing
    refreshed_at: Mapped[datetime] = mapped_column(TZ)


class UniverseMember(Base):
    """Daily universe snapshot (``scanner/universe.py``): every NSE cash symbol we hold bars for,
    with the reason it is in or out of the scan."""

    __tablename__ = "universe_members"
    __table_args__ = (Index("ix_universe_members_day_included", "day", "included"),)

    day: Mapped[date] = mapped_column(Date, primary_key=True)
    symbol: Mapped[str] = mapped_column(String(64), primary_key=True)
    exchange: Mapped[str] = mapped_column(String(4))
    token: Mapped[str] = mapped_column(String(20))
    fno: Mapped[bool] = mapped_column(Boolean, default=False)
    included: Mapped[bool] = mapped_column(Boolean)
    reason: Mapped[str] = mapped_column(String(24))  # ok | illiquid | no_bars | stale | short
    adv_inr_cr: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    last_bar: Mapped[date | None] = mapped_column(Date)
    bars: Mapped[int] = mapped_column(Integer, default=0)


HYPERTABLES = {
    "candles_1m": "7 days",
    "candles_1d": "365 days",
    "chain_snapshots": "1 day",
}

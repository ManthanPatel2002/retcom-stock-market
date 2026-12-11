"""Schema ``hist`` (TimescaleDB): securities, candles (prices in integer paise), corporate actions,
index membership, fundamentals, calendar, backfill jobs and import log.

Prices: BIGINT paise (integer minor units, INR) - exact and compresses well. SmartAPI prices have at
most 2 decimals (probed 2026-12-07); anything finer is rounded HALF_UP and counted per job.
Times: timestamptz (UTC). Daily bars keep SmartAPI's stamp (00:00 IST = 18:30 UTC the day before).
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    MetaData,
    Numeric,
    SmallInteger,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

SCHEMA = "hist"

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
MONEY = Numeric(24, 4)


class Base(DeclarativeBase):
    metadata = metadata


class Security(Base):
    """One row per (exchange, token). Rows are never deleted: a token that leaves the master is
    marked inactive with ``last_seen`` (delisted / merged / suspended)."""

    __tablename__ = "securities"
    __table_args__ = (UniqueConstraint("exchange", "token"),)

    security_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    exchange: Mapped[str] = mapped_column(String(4))
    token: Mapped[str] = mapped_column(String(20))
    kind: Mapped[str] = mapped_column(String(4), index=True)  # EQ | IDX
    symbol: Mapped[str] = mapped_column(String(64), index=True)  # e.g. RELIANCE (no series)
    series: Mapped[str] = mapped_column(String(8), default="")  # EQ, BE, BZ, SM, ST ...
    name: Mapped[str] = mapped_column(String(100), default="")
    isin: Mapped[str | None] = mapped_column(String(12), index=True)
    first_seen: Mapped[date] = mapped_column(Date)
    last_seen: Mapped[date] = mapped_column(Date)
    active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    first_bar_1d: Mapped[date | None] = mapped_column(
        Date
    )  # first daily bar we hold (listing proxy)


class SymbolHistory(Base):
    """Symbol / series changes per security (renames)."""

    __tablename__ = "symbol_history"

    security_id: Mapped[int] = mapped_column(
        ForeignKey(f"{SCHEMA}.securities.security_id"), primary_key=True
    )
    valid_from: Mapped[date] = mapped_column(Date, primary_key=True)
    symbol: Mapped[str] = mapped_column(String(64))
    series: Mapped[str] = mapped_column(String(8), default="")


class _Bar:
    security_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ts: Mapped[datetime] = mapped_column(TZ, primary_key=True)
    open_p: Mapped[int] = mapped_column(BigInteger)  # paise
    high_p: Mapped[int] = mapped_column(BigInteger)
    low_p: Mapped[int] = mapped_column(BigInteger)
    close_p: Mapped[int] = mapped_column(BigInteger)
    volume: Mapped[int] = mapped_column(BigInteger, default=0)
    vintage: Mapped[date] = mapped_column(Date)  # download date = adjustment basis of the prices


class Candle1d(_Bar, Base):
    __tablename__ = "candles_1d"


class Candle1m(_Bar, Base):
    __tablename__ = "candles_1m"


class Candle5m(_Bar, Base):
    """Roll-up of 1m, written by the runner right after each 1-minute job (store.rollup)."""

    __tablename__ = "candles_5m"


class Candle15m(_Bar, Base):
    __tablename__ = "candles_15m"


class Candle1h(_Bar, Base):
    __tablename__ = "candles_1h"


class CorpAction(Base):
    __tablename__ = "corp_actions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(64), index=True)
    series: Mapped[str] = mapped_column(String(8), default="")
    security_id: Mapped[int | None] = mapped_column(Integer, index=True)
    ex_date: Mapped[date] = mapped_column(Date, index=True)
    record_date: Mapped[date | None] = mapped_column(Date)
    kind: Mapped[str] = mapped_column(String(16))  # dividend|bonus|split|rights|buyback|other
    ratio_num: Mapped[int | None] = mapped_column(Integer)  # bonus a:b -> a new per b held
    ratio_den: Mapped[int | None] = mapped_column(Integer)
    fv_from: Mapped[Decimal | None] = mapped_column(MONEY)  # split face values (INR)
    fv_to: Mapped[Decimal | None] = mapped_column(MONEY)
    cash_amount: Mapped[Decimal | None] = mapped_column(MONEY)  # dividend per share
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    price_factor: Mapped[Decimal | None] = mapped_column(Numeric(20, 10))  # bonus/split only
    purpose: Mapped[str] = mapped_column(String(300))
    source: Mapped[str] = mapped_column(String(40))
    source_ref: Mapped[str] = mapped_column(String(200))
    __table_args__ = (UniqueConstraint("symbol", "series", "ex_date", "purpose"),)


class IndexMembership(Base):
    """Constituent lists as published on ``as_of``; history builds up from repeated snapshots."""

    __tablename__ = "index_membership"

    index_code: Mapped[str] = mapped_column(String(32), primary_key=True)
    as_of: Mapped[date] = mapped_column(Date, primary_key=True)
    symbol: Mapped[str] = mapped_column(String(64), primary_key=True)
    isin: Mapped[str | None] = mapped_column(String(12))
    industry: Mapped[str] = mapped_column(String(100), default="")
    company: Mapped[str] = mapped_column(String(200), default="")
    source_ref: Mapped[str] = mapped_column(String(200))


class Fundamental(Base):
    """Long format, one value per (security, period, statement item, basis, source, vintage).
    ``available_at`` = filing time, or the LODR Reg. 33 lag rule when unknown (``lag_rule``)."""

    __tablename__ = "fundamentals"

    symbol: Mapped[str] = mapped_column(String(64), primary_key=True)
    period_end: Mapped[date] = mapped_column(Date, primary_key=True)
    period_type: Mapped[str] = mapped_column(String(1), primary_key=True)  # Q | Y
    statement: Mapped[str] = mapped_column(String(16), primary_key=True)  # pl|quarters|bs|cf|meta
    item: Mapped[str] = mapped_column(String(80), primary_key=True)
    basis: Mapped[str] = mapped_column(String(12), primary_key=True)  # consolidated|standalone
    source: Mapped[str] = mapped_column(String(24), primary_key=True)
    vintage: Mapped[date] = mapped_column(Date, primary_key=True)
    value: Mapped[Decimal | None] = mapped_column(MONEY)
    unit: Mapped[str] = mapped_column(String(12))  # INR | count | ratio
    currency: Mapped[str | None] = mapped_column(String(3))
    available_at: Mapped[datetime] = mapped_column(TZ)
    available_rule: Mapped[str] = mapped_column(String(12))  # filed | lag_rule
    source_ref: Mapped[str] = mapped_column(String(200))


class TradingDay(Base):
    __tablename__ = "calendar"

    day: Mapped[date] = mapped_column(Date, primary_key=True)
    segment: Mapped[str] = mapped_column(String(8), primary_key=True)  # NSE_EQ
    kind: Mapped[str] = mapped_column(String(10))  # normal | special
    source: Mapped[str] = mapped_column(String(24))


class Job(Base):
    """One download unit: (security, interval, period). ``period`` = 'all' for daily history or
    a year ('2024') for 1-minute history."""

    __tablename__ = "jobs"
    __table_args__ = (UniqueConstraint("security_id", "interval", "period"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    night: Mapped[int] = mapped_column(SmallInteger, index=True)
    priority: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    security_id: Mapped[int] = mapped_column(ForeignKey(f"{SCHEMA}.securities.security_id"))
    interval: Mapped[str] = mapped_column(String(16))  # ONE_DAY | ONE_MINUTE
    period: Mapped[str] = mapped_column(String(12))
    status: Mapped[str] = mapped_column(String(10), index=True)  # pending|done|failed|nodata
    attempts: Mapped[int] = mapped_column(SmallInteger, default=0, server_default="0")
    calls: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    rows: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    rounded: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    flags: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0"
    )  # quality flags (see quality.py)
    error: Mapped[str] = mapped_column(String(80), default="", server_default="")
    updated_at: Mapped[datetime | None] = mapped_column(TZ)


class ImportLog(Base):
    """Files imported (manual inbox and the md-bulk Parquet lake): skip unchanged files."""

    __tablename__ = "import_log"

    path: Mapped[str] = mapped_column(String(300), primary_key=True)
    kind: Mapped[str] = mapped_column(String(24))
    size: Mapped[int] = mapped_column(BigInteger)
    mtime: Mapped[float] = mapped_column(Numeric(20, 6))
    sha256: Mapped[str] = mapped_column(String(64))
    rows: Mapped[int] = mapped_column(Integer)
    imported_at: Mapped[datetime] = mapped_column(TZ)


HYPERTABLES = {
    "candles_1m": "30 days",
    "candles_5m": "180 days",
    "candles_15m": "365 days",
    "candles_1h": "730 days",
    "candles_1d": "730 days",
}

# Derived timeframes, buckets anchored at 09:15 IST (03:45 UTC).
# Stored roll-up tables (filled per security and range by store.rollup, compressed like 1m):
# 5m <- 1m, 15m <- 5m, 1h <- 15m. TimescaleDB continuous aggregates were tried and rejected:
# their refresh took ~18 s per year even on a few thousand rows (2.32, measured 2026-12-08).
# Plain views computed on read (always filter by security_id and time): 3m, 10m, 30m from the
# nearest stored table, 1w and 1mo (IST) from 1d.
ORIGIN_0915 = "2000-01-03 03:45:00+00"
ROLLUPS: tuple[tuple[str, str, str], ...] = (
    ("candles_5m", "candles_1m", "5 minutes"),
    ("candles_15m", "candles_5m", "15 minutes"),
    ("candles_1h", "candles_15m", "1 hour"),
)
INTRADAY_VIEWS: tuple[tuple[str, str, str], ...] = (
    ("candles_3m", "candles_1m", "3 minutes"),
    ("candles_10m", "candles_5m", "10 minutes"),
    ("candles_30m", "candles_15m", "30 minutes"),
)
DAILY_VIEWS: tuple[tuple[str, str], ...] = (("candles_1w", "1 week"), ("candles_1mo", "1 month"))

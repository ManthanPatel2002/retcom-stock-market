"""ORM for schema ``advisor`` (SQLAlchemy 2). Portable: PostgreSQL (approved) or SQLite (dev/dry
run).

Money and prices use ``DecimalType``: NUMERIC on PostgreSQL, exact TEXT on SQLite (never float).
Datetimes use ``UTCDateTime``: always timezone-aware UTC on read.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Dialect,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    Numeric,
    String,
    UniqueConstraint,
    create_engine,
    event,
    text,
)
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from sqlalchemy.types import TypeDecorator, TypeEngine

SCHEMA = "advisor"
metadata = MetaData(schema=SCHEMA)


class DecimalType(TypeDecorator[Decimal]):
    impl = String(40)
    cache_ok = True

    def load_dialect_impl(self, dialect: Dialect) -> TypeEngine[Any]:
        if dialect.name == "postgresql":
            return dialect.type_descriptor(Numeric(24, 8))
        return dialect.type_descriptor(String(40))

    def process_bind_param(self, value: Decimal | None, dialect: Dialect) -> Any:
        if value is None:
            return None
        if not isinstance(value, Decimal) or not value.is_finite():
            raise TypeError("DecimalType needs a finite Decimal")
        return value if dialect.name == "postgresql" else str(value)

    def process_result_value(self, value: Any, dialect: Dialect) -> Decimal | None:
        return None if value is None else Decimal(str(value))


class UTCDateTime(TypeDecorator[datetime]):
    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("naive datetime not allowed")
        return value.astimezone(UTC)

    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


class Base(DeclarativeBase):
    metadata = metadata


def now_utc() -> datetime:
    return datetime.now(UTC)


class Run(Base):
    __tablename__ = "runs"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    type: Mapped[str] = mapped_column(String(20))
    started_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now_utc)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    status: Mapped[str] = mapped_column(String(20), default="running")
    cost_usd: Mapped[Decimal | None] = mapped_column(DecimalType)
    notes: Mapped[str] = mapped_column(String(2000), default="")


class Snapshot(Base):
    __tablename__ = "snapshots"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    run_id: Mapped[str | None] = mapped_column(String(64), index=True)
    kind: Mapped[str] = mapped_column(String(40), index=True)
    source: Mapped[str] = mapped_column(String(80))
    as_of: Mapped[datetime] = mapped_column(UTCDateTime)
    available_at: Mapped[datetime] = mapped_column(UTCDateTime)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now_utc)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON)
    checksum: Mapped[str] = mapped_column(String(64))


class AgentReportRow(Base):
    __tablename__ = "agent_reports"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(64), index=True)
    agent: Mapped[str] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now_utc)
    report: Mapped[dict[str, Any]] = mapped_column(JSON)


class AgentViewRow(Base):
    __tablename__ = "agent_views"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(64), index=True)
    agent: Mapped[str] = mapped_column(String(40), index=True)
    instrument: Mapped[str] = mapped_column(String(60))
    bias: Mapped[str] = mapped_column(String(10))
    strength: Mapped[Decimal] = mapped_column(DecimalType)
    horizon: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now_utc)
    ref_price: Mapped[Decimal | None] = mapped_column(DecimalType)
    scored_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    outcome: Mapped[str | None] = mapped_column(String(10))  # correct / wrong / flat / no_data
    move_pct: Mapped[Decimal | None] = mapped_column(DecimalType)


class Recommendation(Base):
    __tablename__ = "recommendations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    run_id: Mapped[str] = mapped_column(String(64), index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now_utc)
    strategy_id: Mapped[str] = mapped_column(String(40), index=True)
    strategy_version: Mapped[int] = mapped_column(Integer)
    timeframe: Mapped[str] = mapped_column(String(20), index=True)
    exchange: Mapped[str] = mapped_column(String(8))
    symbol: Mapped[str] = mapped_column(String(40), index=True)
    segment: Mapped[str] = mapped_column(String(12))
    side: Mapped[str] = mapped_column(String(4))
    entry_type: Mapped[str] = mapped_column(String(20))
    entry: Mapped[Decimal] = mapped_column(DecimalType)
    stop_loss: Mapped[Decimal] = mapped_column(DecimalType)
    targets: Mapped[list[dict[str, Any]]] = mapped_column(JSON)
    valid_until: Mapped[datetime] = mapped_column(UTCDateTime)
    quantity: Mapped[int] = mapped_column(Integer)
    lots: Mapped[int] = mapped_column(Integer)
    lot_size: Mapped[int] = mapped_column(Integer)
    risk_inr: Mapped[Decimal] = mapped_column(DecimalType)
    risk_pct: Mapped[Decimal] = mapped_column(DecimalType)
    reward_risk: Mapped[Decimal] = mapped_column(DecimalType)
    costs_est_inr: Mapped[Decimal] = mapped_column(DecimalType)
    confidence_score: Mapped[Decimal] = mapped_column(DecimalType)
    confidence_band: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(20), default="proposed", index=True)
    phase: Mapped[str] = mapped_column(String(12))
    record: Mapped[dict[str, Any]] = mapped_column(JSON)  # full submitted + computed record
    # Multi-agent (docs/agents/ARCHITECTURE.md §8): owner agent, its horizon and instrument kind;
    # published = leader book (shown as a recommendation), False = the agent's own paper book.
    agent: Mapped[str] = mapped_column(String(40), default="", index=True)
    horizon: Mapped[str] = mapped_column(String(12), default="")
    instrument_kind: Mapped[str] = mapped_column(String(8), default="equity")
    decision_id: Mapped[str | None] = mapped_column(String(36), index=True)
    published: Mapped[bool] = mapped_column(Boolean, default=True, index=True)


class RecEvent(Base):
    __tablename__ = "rec_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    rec_id: Mapped[str] = mapped_column(ForeignKey(f"{SCHEMA}.recommendations.id"), index=True)
    at: Mapped[datetime] = mapped_column(UTCDateTime)
    event: Mapped[str] = mapped_column(String(30))
    price: Mapped[Decimal | None] = mapped_column(DecimalType)
    quantity: Mapped[int | None] = mapped_column(Integer)
    note: Mapped[str] = mapped_column(String(300), default="")


class PaperTrade(Base):
    __tablename__ = "paper_trades"
    rec_id: Mapped[str] = mapped_column(
        ForeignKey(f"{SCHEMA}.recommendations.id"), primary_key=True
    )
    entry_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    entry_price: Mapped[Decimal | None] = mapped_column(DecimalType)
    qty_open: Mapped[int] = mapped_column(Integer, default=0)
    qty_closed: Mapped[int] = mapped_column(Integer, default=0)
    exit_value: Mapped[Decimal] = mapped_column(DecimalType, default=Decimal(0))
    exit_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    exit_reason: Mapped[str | None] = mapped_column(String(30))
    gross_pnl: Mapped[Decimal | None] = mapped_column(DecimalType)
    charges: Mapped[dict[str, str] | None] = mapped_column(JSON)
    net_pnl: Mapped[Decimal | None] = mapped_column(DecimalType)
    r_multiple: Mapped[Decimal | None] = mapped_column(DecimalType)
    mae: Mapped[Decimal | None] = mapped_column(DecimalType)  # worst adverse price seen
    mfe: Mapped[Decimal | None] = mapped_column(DecimalType)  # best favourable price seen
    last_checked_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    # open trades: last bar close, its time, net P&L if closed there (incl. charges); migration 0008
    mark_price: Mapped[Decimal | None] = mapped_column(DecimalType)
    mark_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    mark_pnl: Mapped[Decimal | None] = mapped_column(DecimalType)


class Veto(Base):
    __tablename__ = "vetoes"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(64), index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now_utc)
    symbol: Mapped[str] = mapped_column(String(40))
    strategy_id: Mapped[str] = mapped_column(String(40))
    reasons: Mapped[list[str]] = mapped_column(JSON)
    candidate: Mapped[dict[str, Any]] = mapped_column(JSON)


class StrategyVersion(Base):
    __tablename__ = "strategy_versions"
    strategy_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=True)
    # candidate / backtested / paper / approved / suspended / retired (agents/lifecycle.py)
    status: Mapped[str] = mapped_column(String(12))
    params: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now_utc)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    agent: Mapped[str] = mapped_column(String(40), default="", index=True)
    horizon: Mapped[str] = mapped_column(String(12), default="")
    status_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    status_note: Mapped[str] = mapped_column(String(300), default="")


class StrategyBacktest(Base):
    """One backtest or walk-forward report of a 5-style strategy (strategies/PLAN-5-STYLES.md).
    ``report`` is the JSON the Paper Trading UI renders (metrics, gates, equity, years, windows)."""

    __tablename__ = "strategy_backtests"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    strategy_id: Mapped[str] = mapped_column(String(40), index=True)
    kind: Mapped[str] = mapped_column(String(16))  # backtest / walk_forward
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now_utc)
    start_day: Mapped[date] = mapped_column(Date)
    end_day: Mapped[date] = mapped_column(Date)
    params: Mapped[dict[str, Any]] = mapped_column(JSON)
    synthetic: Mapped[bool] = mapped_column(Boolean, default=False)
    trades: Mapped[int] = mapped_column(Integer, default=0)
    report: Mapped[dict[str, Any]] = mapped_column(JSON)
    agent: Mapped[str] = mapped_column(String(40), default="", index=True)
    horizon: Mapped[str] = mapped_column(String(12), default="")
    strategy_version: Mapped[int | None] = mapped_column(Integer)
    split: Mapped[str] = mapped_column(String(16), default="")  # develop / validate / test / all


class AgentWeights(Base):
    __tablename__ = "agent_weights"
    version: Mapped[int] = mapped_column(Integer, primary_key=True)
    status: Mapped[str] = mapped_column(String(12))  # active / shadow / retired
    weights: Mapped[dict[str, str]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now_utc)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class Change(Base):
    __tablename__ = "changes"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now_utc)
    kind: Mapped[str] = mapped_column(String(20))  # strategy_params / agent_weights / risk_config
    target: Mapped[str] = mapped_column(String(60))
    hypothesis: Mapped[str] = mapped_column(String(1000))
    before: Mapped[dict[str, Any]] = mapped_column(JSON)
    after: Mapped[dict[str, Any]] = mapped_column(JSON)
    before_metrics: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    after_metrics: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(20), default="proposed")
    evidence: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    rollback_of: Mapped[int | None] = mapped_column(Integer)


class AgentCandidate(Base):
    """A trade candidate produced by a trader agent's strategy in a run (``advisor agents scan``).
    Levels are computed by code; agents refer to the row by id and never retype them."""

    __tablename__ = "agent_candidates"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    run_id: Mapped[str] = mapped_column(String(64), index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now_utc)
    agent: Mapped[str] = mapped_column(String(40), index=True)
    strategy_id: Mapped[str] = mapped_column(String(40))
    strategy_version: Mapped[int] = mapped_column(Integer)
    version_status: Mapped[str] = mapped_column(String(12))  # approved / paper
    horizon: Mapped[str] = mapped_column(String(12))
    instrument_kind: Mapped[str] = mapped_column(String(8))
    symbol: Mapped[str] = mapped_column(String(40), index=True)
    side: Mapped[str] = mapped_column(String(4))
    bullish: Mapped[bool] = mapped_column(Boolean)
    candidate: Mapped[dict[str, Any]] = mapped_column(JSON)  # advisor.models.Candidate
    reasons: Mapped[list[str]] = mapped_column(JSON, default=list)
    knowledge: Mapped[list[str]] = mapped_column(JSON, default=list)
    data_coverage: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(12), default="open")  # open / decided / expired


class Decision(Base):
    """The leader's consensus for one symbol x horizon in a run (ARCHITECTURE §2.3)."""

    __tablename__ = "decisions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    run_id: Mapped[str] = mapped_column(String(64), index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now_utc)
    symbol: Mapped[str] = mapped_column(String(40), index=True)
    horizon: Mapped[str] = mapped_column(String(12))
    votes: Mapped[list[dict[str, Any]]] = mapped_column(JSON)
    weights: Mapped[dict[str, str]] = mapped_column(JSON)
    score: Mapped[Decimal] = mapped_column(DecimalType)
    threshold: Mapped[Decimal] = mapped_column(DecimalType)
    # buy / sell / no_trade / route_option
    final: Mapped[str] = mapped_column(String(20))
    size_mult: Mapped[Decimal] = mapped_column(DecimalType, default=Decimal(1))
    tranches: Mapped[int] = mapped_column(Integer, default=1)
    rule: Mapped[str] = mapped_column(String(40))
    reason: Mapped[str] = mapped_column(String(600))
    candidate_id: Mapped[str | None] = mapped_column(String(36))
    # proposed / dropped / published / vetoed / not_published / no_trade
    status: Mapped[str] = mapped_column(String(16), default="proposed")
    rec_id: Mapped[str | None] = mapped_column(String(36))
    note: Mapped[str] = mapped_column(String(300), default="")


class AgentStatus(Base):
    """Per-agent switch: active or paused (drawdown limit, or the user's kill switch)."""

    __tablename__ = "agent_status"
    agent: Mapped[str] = mapped_column(String(40), primary_key=True)
    status: Mapped[str] = mapped_column(String(12), default="active")  # active / paused
    reason: Mapped[str] = mapped_column(String(300), default="")
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now_utc)
    updated_by: Mapped[str] = mapped_column(String(40), default="engine")


class ResearchRequest(Base):
    """A strategy idea the user queued from the web app; the weekly Claude Code run reads it."""

    __tablename__ = "research_requests"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now_utc)
    agent: Mapped[str] = mapped_column(String(40), index=True)
    horizon: Mapped[str] = mapped_column(String(12), default="")
    text: Mapped[str] = mapped_column(String(1000))
    status: Mapped[str] = mapped_column(String(12), default="open")  # open / picked / done
    result: Mapped[str] = mapped_column(String(1000), default="")


class KbDocument(Base):
    """One source document in the knowledge search index (``retcom_market.rag``).

    The index in Qdrant is derived data; this manifest records what was indexed, from which content
    hash, and when."""

    __tablename__ = "kb_documents"
    doc_id: Mapped[str] = mapped_column(String(300), primary_key=True)
    kind: Mapped[str] = mapped_column(String(16))  # knowledge / news / company_doc / strategy_doc
    source: Mapped[str] = mapped_column(String(600))  # repo path or URL
    title: Mapped[str] = mapped_column(String(300), default="")
    sha256: Mapped[str] = mapped_column(String(64))
    version: Mapped[int] = mapped_column(Integer, default=1)  # +1 on every content change
    chunk_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    embedding_model: Mapped[str] = mapped_column(String(160))
    published_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    review_by: Mapped[date | None] = mapped_column(Date, nullable=True)
    ingested_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now_utc)
    status: Mapped[str] = mapped_column(String(12), default="indexed")  # indexed / removed
    issues: Mapped[list[str]] = mapped_column(JSON, default=list)


class KbIngestRun(Base):
    """One run of ``bin/kb index``: counts and errors, for freshness and job monitoring."""

    __tablename__ = "kb_ingest_runs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    started_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now_utc)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    kinds: Mapped[str] = mapped_column(String(100))
    full: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(12), default="running")  # running / ok / error
    stats: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    error: Mapped[str] = mapped_column(String(300), default="")


class ScanRun(Base):
    """One market-wide scan (``scanner/engine.py``) of one strategy version: the bar day it
    covered (the incremental cursor), counts, and why it was skipped if it was."""

    __tablename__ = "scan_runs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    mode: Mapped[str] = mapped_column(String(10))  # eod | intraday
    strategy_id: Mapped[str] = mapped_column(String(40))
    strategy_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bar_day: Mapped[date | None] = mapped_column(Date, nullable=True)  # last bar day scanned
    started_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now_utc)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(12))  # ok | skipped | error
    symbols: Mapped[int] = mapped_column(Integer, default=0)
    forming: Mapped[int] = mapped_column(Integer, default=0)
    confirmed: Mapped[int] = mapped_column(Integer, default=0)
    note: Mapped[str] = mapped_column(String(200), default="")


class Opportunity(Base):
    """A setup tracked across scans (``scanner/states.py``). One active row per
    (strategy, version, symbol, side); a terminal row is never reopened."""

    __tablename__ = "opportunities"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    strategy_id: Mapped[str] = mapped_column(String(40))
    strategy_version: Mapped[int] = mapped_column(Integer)
    agent: Mapped[str] = mapped_column(String(40), default="")
    style: Mapped[str] = mapped_column(String(20), default="")
    symbol: Mapped[str] = mapped_column(String(40))
    side: Mapped[str] = mapped_column(String(4))
    state: Mapped[str] = mapped_column(String(16))
    setup_day: Mapped[date] = mapped_column(Date)  # first bar day the setup was seen
    last_seen_day: Mapped[date] = mapped_column(Date)
    trigger: Mapped[str] = mapped_column(String(120), default="")
    trigger_level: Mapped[Decimal | None] = mapped_column(DecimalType, nullable=True)
    entry: Mapped[Decimal | None] = mapped_column(DecimalType, nullable=True)
    stop: Mapped[Decimal | None] = mapped_column(DecimalType, nullable=True)
    targets: Mapped[list[Any]] = mapped_column(JSON, default=list)
    valid_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    reasons: Mapped[list[str]] = mapped_column(JSON, default=list)
    rec_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    data_quality: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now_utc)
    closed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class OpportunityEvent(Base):
    """Every state change of an opportunity (append-only)."""

    __tablename__ = "opportunity_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    opportunity_id: Mapped[str] = mapped_column(ForeignKey(f"{SCHEMA}.opportunities.id"))
    at: Mapped[datetime] = mapped_column(UTCDateTime, default=now_utc)
    from_state: Mapped[str] = mapped_column(String(16), default="")
    to_state: Mapped[str] = mapped_column(String(16))
    reason: Mapped[str] = mapped_column(String(200), default="")
    scan_run_id: Mapped[int | None] = mapped_column(Integer, nullable=True)


Index("ix_advisor_rec_status_tf", Recommendation.status, Recommendation.timeframe)
Index("ix_advisor_kb_documents_kind", KbDocument.kind)
Index("ix_advisor_scan_runs_strategy_started", ScanRun.strategy_id, ScanRun.started_at)
Index("ix_advisor_opportunities_state_updated", Opportunity.state, Opportunity.updated_at)
Index("ix_advisor_opportunities_symbol", Opportunity.symbol)
Index(
    "ix_advisor_opportunities_key",
    Opportunity.strategy_id,
    Opportunity.strategy_version,
    Opportunity.symbol,
    Opportunity.side,
)
Index("ix_advisor_opportunity_events_opp", OpportunityEvent.opportunity_id)


ACTIVE_JOB = "status IN ('queued', 'running', 'paused')"


class Job(Base):
    """One unit of background work (``jobs/``). Claimed with ``FOR UPDATE SKIP LOCKED``; a lease
    + heartbeat lets a restarted worker take back work whose worker died. ``dedupe_key`` is unique
    among active jobs, so the same work is never queued twice."""

    __tablename__ = "jobs"
    __table_args__ = (
        Index("ix_advisor_jobs_status_priority", "status", "priority", "run_after"),
        Index("ix_advisor_jobs_kind_created", "kind", "created_at"),
        Index(
            "uq_advisor_jobs_dedupe_active",
            "dedupe_key",
            unique=True,
            postgresql_where=text(ACTIVE_JOB),
            sqlite_where=text(ACTIVE_JOB),
        ),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kind: Mapped[str] = mapped_column(String(32))
    klass: Mapped[str] = mapped_column(String(12))  # monitor | scan | ingest | ... (jobs.toml)
    priority: Mapped[int] = mapped_column(Integer)  # lower runs first
    status: Mapped[str] = mapped_column(String(10))  # queued|running|paused|done|failed|cancelled
    dedupe_key: Mapped[str | None] = mapped_column(String(160), nullable=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    result: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    progress: Mapped[int] = mapped_column(Integer, default=0)  # 0..100
    progress_note: Mapped[str] = mapped_column(String(120), default="")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, default=3)
    run_after: Mapped[datetime] = mapped_column(UTCDateTime)
    lease_until: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    worker: Mapped[str] = mapped_column(String(64), default="")
    cancel_requested: Mapped[bool] = mapped_column(Boolean, default=False)
    error: Mapped[str] = mapped_column(String(200), default="")
    requested_by: Mapped[str] = mapped_column(String(40), default="")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now_utc)
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class JobWorker(Base):
    """Worker liveness for the System page: one row per worker name."""

    __tablename__ = "job_workers"
    name: Mapped[str] = mapped_column(String(64), primary_key=True)
    started_at: Mapped[datetime] = mapped_column(UTCDateTime)
    heartbeat_at: Mapped[datetime] = mapped_column(UTCDateTime)
    state: Mapped[str] = mapped_column(String(12))  # running | draining | stopped
    running: Mapped[int] = mapped_column(Integer, default=0)
    note: Mapped[str] = mapped_column(String(200), default="")


class CalibrationReport(Base):
    """Observed outcome rate per confidence band (``advisor/calibration.py``), from closed paper
    trades only: live, out-of-sample results. Never backtest in-sample or holdout data."""

    __tablename__ = "calibration_reports"
    __table_args__ = (Index("ix_advisor_calibration_scope_created", "scope", "created_at"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now_utc)
    scope: Mapped[str] = mapped_column(String(60))  # all | agent:<name> | strategy:<id>
    source: Mapped[str] = mapped_column(String(40))  # paper_closed
    window_start: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    window_end: Mapped[datetime] = mapped_column(UTCDateTime)
    n: Mapped[int] = mapped_column(Integer)
    wins: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(14))  # calibrated | uncalibrated
    bands: Mapped[list[dict[str, Any]]] = mapped_column(JSON)
    diagnostics: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    note: Mapped[str] = mapped_column(String(300), default="")


class ResearchSession(Base):
    """One manually started research session (``research/``). ``active`` is TRUE while the session
    is live and NULL afterwards; its unique constraint allows one live session at a time."""

    __tablename__ = "research_sessions"
    __table_args__ = (
        UniqueConstraint("active", name="uq_advisor_research_sessions_active"),
        UniqueConstraint(
            "user_id", "idempotency_key", name="uq_advisor_research_sessions_user_key"
        ),
        Index("ix_advisor_research_sessions_created", "created_at"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer)
    idempotency_key: Mapped[str] = mapped_column(String(64))
    trigger: Mapped[str] = mapped_column(String(12), default="manual")
    # queued | running | cancelling | completed | partial | failed | cancelled
    status: Mapped[str] = mapped_column(String(12), default="queued")
    active: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    phase: Mapped[str] = mapped_column(String(16))  # research/phase.py
    session_day: Mapped[date] = mapped_column(Date)  # last completed trading session
    calendar_note: Mapped[str] = mapped_column(String(60), default="")
    run_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    progress: Mapped[int] = mapped_column(Integer, default=0)
    cancel_requested: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now_utc)
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    summary: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    error: Mapped[str] = mapped_column(String(300), default="")


class ResearchStage(Base):
    """One step of a session; the work itself is a row in ``jobs`` (``job_id``). ``result`` is
    written in the same transaction as the step's effects, so a repeated job changes nothing."""

    __tablename__ = "research_stages"
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey(f"{SCHEMA}.research_sessions.id"), primary_key=True
    )
    key: Mapped[str] = mapped_column(String(48), primary_key=True)
    position: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(80))
    agent: Mapped[str] = mapped_column(String(40), default="")
    # pending | queued | running | completed | failed | skipped | cancelled
    status: Mapped[str] = mapped_column(String(12), default="pending")
    job_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    attempt: Mapped[int] = mapped_column(Integer, default=1)
    note: Mapped[str] = mapped_column(String(200), default="")
    error: Mapped[str] = mapped_column(String(300), default="")
    result: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class ResearchEvent(Base):
    """Append-only log of a session (shown in the UI, kept for audit)."""

    __tablename__ = "research_events"
    __table_args__ = (Index("ix_advisor_research_events_session", "session_id", "id"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey(f"{SCHEMA}.research_sessions.id")
    )
    at: Mapped[datetime] = mapped_column(UTCDateTime, default=now_utc)
    stage: Mapped[str] = mapped_column(String(48), default="")
    level: Mapped[str] = mapped_column(String(8), default="info")  # info | warn | error
    message: Mapped[str] = mapped_column(String(300))


class ResearchHypothesis(Base):
    """A strategy idea an agent proposed in a session and what became of it. A testable idea is a
    new ``candidate`` strategy version; an idea that needs new rules goes to the backlog."""

    __tablename__ = "research_hypotheses"
    __table_args__ = (
        Index("ix_advisor_research_hypotheses_session", "session_id"),
        Index("ix_advisor_research_hypotheses_strategy", "strategy_id"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey(f"{SCHEMA}.research_sessions.id")
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now_utc)
    agent: Mapped[str] = mapped_column(String(40))
    kind: Mapped[str] = mapped_column(String(12))  # param_change | new_rule
    strategy_id: Mapped[str] = mapped_column(String(40), default="")
    params: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    text: Mapped[str] = mapped_column(String(1000))
    # testing | duplicate | rejected | backlog | passed | failed | not_tested
    status: Mapped[str] = mapped_column(String(12))
    reason: Mapped[str] = mapped_column(String(500), default="")
    version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    trial_no: Mapped[int] = mapped_column(Integer, default=0)  # versions of the strategy so far
    request_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    result: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class LlmCall(Base):
    """One HTTP request to the LLM provider: usage, latency, outcome. Never the prompt text or
    the key. The row is written before the request, so a crash still counts against the budget."""

    __tablename__ = "llm_calls"
    __table_args__ = (
        Index("ix_advisor_llm_calls_session", "session_id"),
        Index("ix_advisor_llm_calls_created", "created_at"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=now_utc)
    session_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    provider: Mapped[str] = mapped_column(String(20), default="openrouter")
    role: Mapped[str] = mapped_column(String(40))
    requested: Mapped[list[str]] = mapped_column(JSON)
    model: Mapped[str] = mapped_column(String(100), default="")  # the one that answered
    status: Mapped[str] = mapped_column(String(10), default="started")  # started | ok | error
    error_code: Mapped[str] = mapped_column(String(20), default="")
    http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0)
    cost_usd: Mapped[Decimal | None] = mapped_column(DecimalType, nullable=True)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    prompt_sha256: Mapped[str] = mapped_column(String(64), default="")


def make_engine(url: str) -> Engine:
    if url.startswith("sqlite"):
        eng = create_engine(url, execution_options={"schema_translate_map": {SCHEMA: None}})

        @event.listens_for(eng, "connect")
        def _fk(dbapi_conn: Any, _rec: Any) -> None:
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()

        return eng
    return create_engine(url, pool_pre_ping=True)


def create_all_sqlite(engine: Engine) -> None:
    """Dev/dry-run only. PostgreSQL uses Alembic migration 0002."""
    if engine.dialect.name != "sqlite":
        raise RuntimeError("use alembic for PostgreSQL")
    metadata.create_all(engine)


def make_session_factory(engine: Engine) -> sessionmaker[Any]:
    return sessionmaker(engine, expire_on_commit=False)

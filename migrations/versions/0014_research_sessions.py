"""research sessions: advisor.research_sessions, _stages, _events, _hypotheses, llm_calls
(manual "Start Researching", workspace docs/implementation/manual-research-architecture.md).

Additive and idempotent: creates the tables only if missing. Frozen column definitions (no model
imports). The tables are the audit history of research; nothing prunes them.

Revision ID: 0014 Revises: 0013 Create Date: 2026-12-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TZ = sa.DateTime(timezone=True)
S = "advisor"
SESSION_FK = "advisor.research_sessions.id"


def _tables() -> set[str]:
    return set(sa.inspect(op.get_bind()).get_table_names(schema=S))


def _session_fk() -> sa.Column[str]:
    return sa.Column("session_id", sa.String(36), sa.ForeignKey(SESSION_FK), nullable=False)


def upgrade() -> None:
    have = _tables()
    if "research_sessions" not in have:
        op.create_table(
            "research_sessions",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("idempotency_key", sa.String(64), nullable=False),
            sa.Column("trigger", sa.String(12), nullable=False),
            sa.Column("status", sa.String(12), nullable=False),
            sa.Column("active", sa.Boolean(), nullable=True),
            sa.Column("phase", sa.String(16), nullable=False),
            sa.Column("session_day", sa.Date(), nullable=False),
            sa.Column("calendar_note", sa.String(60), nullable=False),
            sa.Column("run_id", sa.String(64), nullable=True),
            sa.Column("progress", sa.Integer(), nullable=False),
            sa.Column("cancel_requested", sa.Boolean(), nullable=False),
            sa.Column("created_at", TZ, nullable=False),
            sa.Column("started_at", TZ, nullable=True),
            sa.Column("finished_at", TZ, nullable=True),
            sa.Column("summary", sa.JSON(), nullable=False),
            sa.Column("error", sa.String(300), nullable=False),
            sa.UniqueConstraint("active", name="uq_advisor_research_sessions_active"),
            sa.UniqueConstraint(
                "user_id", "idempotency_key", name="uq_advisor_research_sessions_user_key"
            ),
            schema=S,
        )
        op.create_index(
            "ix_advisor_research_sessions_created", "research_sessions", ["created_at"], schema=S
        )
    if "research_stages" not in have:
        op.create_table(
            "research_stages",
            sa.Column("session_id", sa.String(36), sa.ForeignKey(SESSION_FK), primary_key=True),
            sa.Column("key", sa.String(48), primary_key=True),
            sa.Column("position", sa.Integer(), nullable=False),
            sa.Column("title", sa.String(80), nullable=False),
            sa.Column("agent", sa.String(40), nullable=False),
            sa.Column("status", sa.String(12), nullable=False),
            sa.Column("job_id", sa.Integer(), nullable=True),
            sa.Column("attempt", sa.Integer(), nullable=False),
            sa.Column("note", sa.String(200), nullable=False),
            sa.Column("error", sa.String(300), nullable=False),
            sa.Column("result", sa.JSON(), nullable=False),
            sa.Column("started_at", TZ, nullable=True),
            sa.Column("finished_at", TZ, nullable=True),
            schema=S,
        )
    if "research_events" not in have:
        op.create_table(
            "research_events",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            _session_fk(),
            sa.Column("at", TZ, nullable=False),
            sa.Column("stage", sa.String(48), nullable=False),
            sa.Column("level", sa.String(8), nullable=False),
            sa.Column("message", sa.String(300), nullable=False),
            schema=S,
        )
        op.create_index(
            "ix_advisor_research_events_session", "research_events", ["session_id", "id"], schema=S
        )
    if "research_hypotheses" not in have:
        op.create_table(
            "research_hypotheses",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            _session_fk(),
            sa.Column("created_at", TZ, nullable=False),
            sa.Column("agent", sa.String(40), nullable=False),
            sa.Column("kind", sa.String(12), nullable=False),
            sa.Column("strategy_id", sa.String(40), nullable=False),
            sa.Column("params", sa.JSON(), nullable=False),
            sa.Column("text", sa.String(1000), nullable=False),
            sa.Column("status", sa.String(12), nullable=False),
            sa.Column("reason", sa.String(500), nullable=False),
            sa.Column("version", sa.Integer(), nullable=True),
            sa.Column("trial_no", sa.Integer(), nullable=False),
            sa.Column("request_id", sa.Integer(), nullable=True),
            sa.Column("result", sa.JSON(), nullable=False),
            schema=S,
        )
        op.create_index(
            "ix_advisor_research_hypotheses_session",
            "research_hypotheses",
            ["session_id"],
            schema=S,
        )
        op.create_index(
            "ix_advisor_research_hypotheses_strategy",
            "research_hypotheses",
            ["strategy_id"],
            schema=S,
        )
    if "llm_calls" not in have:
        op.create_table(
            "llm_calls",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("created_at", TZ, nullable=False),
            sa.Column("session_id", sa.String(36), nullable=True),
            sa.Column("provider", sa.String(20), nullable=False),
            sa.Column("role", sa.String(40), nullable=False),
            sa.Column("requested", sa.JSON(), nullable=False),
            sa.Column("model", sa.String(100), nullable=False),
            sa.Column("status", sa.String(10), nullable=False),
            sa.Column("error_code", sa.String(20), nullable=False),
            sa.Column("http_status", sa.Integer(), nullable=True),
            sa.Column("prompt_tokens", sa.Integer(), nullable=False),
            sa.Column("completion_tokens", sa.Integer(), nullable=False),
            sa.Column("cost_usd", sa.Numeric(24, 8), nullable=True),
            sa.Column("latency_ms", sa.Integer(), nullable=False),
            sa.Column("prompt_sha256", sa.String(64), nullable=False),
            schema=S,
        )
        op.create_index("ix_advisor_llm_calls_session", "llm_calls", ["session_id"], schema=S)
        op.create_index("ix_advisor_llm_calls_created", "llm_calls", ["created_at"], schema=S)


def downgrade() -> None:
    have = _tables()
    for t in (
        "llm_calls",
        "research_hypotheses",
        "research_events",
        "research_stages",
        "research_sessions",
    ):
        if t in have:
            op.drop_table(t, schema=S)

"""jobs: advisor.jobs, advisor.job_workers (market-intelligence Phase 5).

Additive and idempotent: creates the tables only if missing. Frozen column definitions (no model
imports). Job rows are operational data; finished ones are pruned after the retention in
``jobs/defaults/jobs.toml``.

Revision ID: 0012 Revises: 0011 Create Date: 2026-12-18
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TZ = sa.DateTime(timezone=True)
ACTIVE = "status IN ('queued', 'running', 'paused')"


def _tables() -> set[str]:
    return set(sa.inspect(op.get_bind()).get_table_names(schema="advisor"))


def upgrade() -> None:
    have = _tables()
    if "jobs" not in have:
        op.create_table(
            "jobs",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("kind", sa.String(32), nullable=False),
            sa.Column("klass", sa.String(12), nullable=False),
            sa.Column("priority", sa.Integer(), nullable=False),
            sa.Column("status", sa.String(10), nullable=False),
            sa.Column("dedupe_key", sa.String(160), nullable=True),
            sa.Column("payload", sa.JSON(), nullable=False),
            sa.Column("result", sa.JSON(), nullable=False),
            sa.Column("progress", sa.Integer(), nullable=False),
            sa.Column("progress_note", sa.String(120), nullable=False),
            sa.Column("attempts", sa.Integer(), nullable=False),
            sa.Column("max_attempts", sa.Integer(), nullable=False),
            sa.Column("run_after", TZ, nullable=False),
            sa.Column("lease_until", TZ, nullable=True),
            sa.Column("worker", sa.String(64), nullable=False),
            sa.Column("cancel_requested", sa.Boolean(), nullable=False),
            sa.Column("error", sa.String(200), nullable=False),
            sa.Column("requested_by", sa.String(40), nullable=False),
            sa.Column("created_at", TZ, nullable=False),
            sa.Column("started_at", TZ, nullable=True),
            sa.Column("finished_at", TZ, nullable=True),
            schema="advisor",
        )
        op.create_index(
            "ix_advisor_jobs_status_priority",
            "jobs",
            ["status", "priority", "run_after"],
            schema="advisor",
        )
        op.create_index(
            "ix_advisor_jobs_kind_created", "jobs", ["kind", "created_at"], schema="advisor"
        )
        op.create_index(
            "uq_advisor_jobs_dedupe_active",
            "jobs",
            ["dedupe_key"],
            unique=True,
            schema="advisor",
            postgresql_where=sa.text(ACTIVE),
        )
    if "job_workers" not in have:
        op.create_table(
            "job_workers",
            sa.Column("name", sa.String(64), primary_key=True),
            sa.Column("started_at", TZ, nullable=False),
            sa.Column("heartbeat_at", TZ, nullable=False),
            sa.Column("state", sa.String(12), nullable=False),
            sa.Column("running", sa.Integer(), nullable=False),
            sa.Column("note", sa.String(200), nullable=False),
            schema="advisor",
        )


def downgrade() -> None:
    have = _tables()
    if "job_workers" in have:
        op.drop_table("job_workers", schema="advisor")
    if "jobs" in have:
        op.drop_table("jobs", schema="advisor")

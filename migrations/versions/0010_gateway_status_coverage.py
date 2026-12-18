"""data gateway: md.provider_status and md.data_coverage (market-intelligence Phase 2).

Additive and idempotent: creates the two tables only if missing. Frozen column definitions (no model
imports). Both tables hold derived data (health counters, coverage counts) and can be rebuilt
(``bin/md providers health``, ``bin/md coverage refresh``).

Revision ID: 0010 Revises: 0009 Create Date: 2026-12-18
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = "md"
TZ = sa.DateTime(timezone=True)


def _tables() -> set[str]:
    return set(sa.inspect(op.get_bind()).get_table_names(schema=SCHEMA))


def upgrade() -> None:
    have = _tables()
    if "provider_status" not in have:
        op.create_table(
            "provider_status",
            sa.Column("provider", sa.String(40), nullable=False),
            sa.Column("enabled", sa.Boolean(), nullable=False),
            sa.Column("verification", sa.String(12), nullable=False),
            sa.Column("state", sa.String(12), nullable=False),
            sa.Column("successes", sa.BigInteger(), nullable=False),
            sa.Column("failures", sa.BigInteger(), nullable=False),
            sa.Column("reliability", sa.Numeric(6, 4), nullable=False),
            sa.Column("latency_ms", sa.Numeric(12, 3), nullable=True),
            sa.Column("breaker", sa.String(10), nullable=False),
            sa.Column("last_success_at", TZ, nullable=True),
            sa.Column("last_failure_at", TZ, nullable=True),
            sa.Column("last_error_code", sa.String(40), nullable=False),
            sa.Column("quota_used", sa.Integer(), nullable=True),
            sa.Column("tools", sa.JSON(), nullable=False),
            sa.Column("tools_sha256", sa.String(64), nullable=False),
            sa.Column("schema_drift", sa.Boolean(), nullable=False),
            sa.Column("updated_at", TZ, nullable=False),
            sa.PrimaryKeyConstraint("provider", name="pk_provider_status"),
            schema=SCHEMA,
        )
    if "data_coverage" not in have:
        op.create_table(
            "data_coverage",
            sa.Column("symbol", sa.String(64), nullable=False),
            sa.Column("category", sa.String(16), nullable=False),
            sa.Column("source", sa.String(40), nullable=False),
            sa.Column("exchange", sa.String(4), nullable=False),
            sa.Column("first_date", sa.Date(), nullable=True),
            sa.Column("last_date", sa.Date(), nullable=True),
            sa.Column("rows", sa.Integer(), nullable=False),
            sa.Column("expected", sa.Integer(), nullable=True),
            sa.Column("gaps", sa.Integer(), nullable=True),
            sa.Column("years", sa.Numeric(5, 2), nullable=True),
            sa.Column("status", sa.String(12), nullable=False),
            sa.Column("refreshed_at", TZ, nullable=False),
            sa.PrimaryKeyConstraint("symbol", "category", "source", name="pk_data_coverage"),
            schema=SCHEMA,
        )
        op.create_index(
            "ix_data_coverage_category_status",
            "data_coverage",
            ["category", "status"],
            schema=SCHEMA,
        )


def downgrade() -> None:
    have = _tables()
    if "data_coverage" in have:
        op.drop_index("ix_data_coverage_category_status", table_name="data_coverage", schema=SCHEMA)
        op.drop_table("data_coverage", schema=SCHEMA)
    if "provider_status" in have:
        op.drop_table("provider_status", schema=SCHEMA)

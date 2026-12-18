"""calibration: advisor.calibration_reports (market-intelligence Phase 6).

Additive and idempotent: creates the table only if missing. Frozen column definitions (no model
imports). Reports are derived from closed paper trades and can be recomputed.

Revision ID: 0013 Revises: 0012 Create Date: 2026-12-18
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TZ = sa.DateTime(timezone=True)


def upgrade() -> None:
    if "calibration_reports" in set(sa.inspect(op.get_bind()).get_table_names(schema="advisor")):
        return
    op.create_table(
        "calibration_reports",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("created_at", TZ, nullable=False),
        sa.Column("scope", sa.String(60), nullable=False),
        sa.Column("source", sa.String(40), nullable=False),
        sa.Column("window_start", TZ, nullable=True),
        sa.Column("window_end", TZ, nullable=False),
        sa.Column("n", sa.Integer(), nullable=False),
        sa.Column("wins", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(14), nullable=False),
        sa.Column("bands", sa.JSON(), nullable=False),
        sa.Column("diagnostics", sa.JSON(), nullable=False),
        sa.Column("note", sa.String(300), nullable=False),
        schema="advisor",
    )
    op.create_index(
        "ix_advisor_calibration_scope_created",
        "calibration_reports",
        ["scope", "created_at"],
        schema="advisor",
    )


def downgrade() -> None:
    if "calibration_reports" in set(sa.inspect(op.get_bind()).get_table_names(schema="advisor")):
        op.drop_table("calibration_reports", schema="advisor")

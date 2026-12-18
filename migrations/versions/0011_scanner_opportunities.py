"""scanner: md.universe_members, advisor.scan_runs, advisor.opportunities,
advisor.opportunity_events (market-intelligence Phase 3).

Additive and idempotent: creates the tables only if missing. Frozen column definitions (no model
imports). Universe snapshots and scan runs are derived data; opportunities are an audit trail of
setups and are kept.

Revision ID: 0011 Revises: 0010 Create Date: 2026-12-18
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TZ = sa.DateTime(timezone=True)
NUM = sa.Numeric(24, 8)  # advisor DecimalType on PostgreSQL


def _tables(schema: str) -> set[str]:
    return set(sa.inspect(op.get_bind()).get_table_names(schema=schema))


def upgrade() -> None:
    md, adv = _tables("md"), _tables("advisor")
    if "universe_members" not in md:
        op.create_table(
            "universe_members",
            sa.Column("day", sa.Date(), nullable=False),
            sa.Column("symbol", sa.String(64), nullable=False),
            sa.Column("exchange", sa.String(4), nullable=False),
            sa.Column("token", sa.String(20), nullable=False),
            sa.Column("fno", sa.Boolean(), nullable=False),
            sa.Column("included", sa.Boolean(), nullable=False),
            sa.Column("reason", sa.String(24), nullable=False),
            sa.Column("adv_inr_cr", sa.Numeric(14, 2), nullable=True),
            sa.Column("last_bar", sa.Date(), nullable=True),
            sa.Column("bars", sa.Integer(), nullable=False),
            sa.PrimaryKeyConstraint("day", "symbol", name="pk_universe_members"),
            schema="md",
        )
        op.create_index(
            "ix_universe_members_day_included",
            "universe_members",
            ["day", "included"],
            schema="md",
        )
    if "scan_runs" not in adv:
        op.create_table(
            "scan_runs",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("mode", sa.String(10), nullable=False),
            sa.Column("strategy_id", sa.String(40), nullable=False),
            sa.Column("strategy_version", sa.Integer(), nullable=True),
            sa.Column("bar_day", sa.Date(), nullable=True),
            sa.Column("started_at", TZ, nullable=False),
            sa.Column("finished_at", TZ, nullable=True),
            sa.Column("status", sa.String(12), nullable=False),
            sa.Column("symbols", sa.Integer(), nullable=False),
            sa.Column("forming", sa.Integer(), nullable=False),
            sa.Column("confirmed", sa.Integer(), nullable=False),
            sa.Column("note", sa.String(200), nullable=False),
            schema="advisor",
        )
        op.create_index(
            "ix_advisor_scan_runs_strategy_started",
            "scan_runs",
            ["strategy_id", "started_at"],
            schema="advisor",
        )
    if "opportunities" not in adv:
        op.create_table(
            "opportunities",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("strategy_id", sa.String(40), nullable=False),
            sa.Column("strategy_version", sa.Integer(), nullable=False),
            sa.Column("agent", sa.String(40), nullable=False),
            sa.Column("style", sa.String(20), nullable=False),
            sa.Column("symbol", sa.String(40), nullable=False),
            sa.Column("side", sa.String(4), nullable=False),
            sa.Column("state", sa.String(16), nullable=False),
            sa.Column("setup_day", sa.Date(), nullable=False),
            sa.Column("last_seen_day", sa.Date(), nullable=False),
            sa.Column("trigger", sa.String(120), nullable=False),
            sa.Column("trigger_level", NUM, nullable=True),
            sa.Column("entry", NUM, nullable=True),
            sa.Column("stop", NUM, nullable=True),
            sa.Column("targets", sa.JSON(), nullable=False),
            sa.Column("valid_until", sa.Date(), nullable=True),
            sa.Column("reasons", sa.JSON(), nullable=False),
            sa.Column("rec_id", sa.String(36), nullable=True),
            sa.Column("data_quality", sa.JSON(), nullable=False),
            sa.Column("created_at", TZ, nullable=False),
            sa.Column("updated_at", TZ, nullable=False),
            sa.Column("closed_at", TZ, nullable=True),
            schema="advisor",
        )
        for name, cols in (
            ("ix_advisor_opportunities_state_updated", ["state", "updated_at"]),
            ("ix_advisor_opportunities_symbol", ["symbol"]),
            ("ix_advisor_opportunities_key", ["strategy_id", "strategy_version", "symbol", "side"]),
        ):
            op.create_index(name, "opportunities", cols, schema="advisor")
    if "opportunity_events" not in adv:
        op.create_table(
            "opportunity_events",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "opportunity_id",
                sa.String(36),
                sa.ForeignKey("advisor.opportunities.id"),
                nullable=False,
            ),
            sa.Column("at", TZ, nullable=False),
            sa.Column("from_state", sa.String(16), nullable=False),
            sa.Column("to_state", sa.String(16), nullable=False),
            sa.Column("reason", sa.String(200), nullable=False),
            sa.Column("scan_run_id", sa.Integer(), nullable=True),
            schema="advisor",
        )
        op.create_index(
            "ix_advisor_opportunity_events_opp",
            "opportunity_events",
            ["opportunity_id"],
            schema="advisor",
        )


def downgrade() -> None:
    md, adv = _tables("md"), _tables("advisor")
    if "opportunity_events" in adv:
        op.drop_table("opportunity_events", schema="advisor")
    if "opportunities" in adv:
        op.drop_table("opportunities", schema="advisor")
    if "scan_runs" in adv:
        op.drop_table("scan_runs", schema="advisor")
    if "universe_members" in md:
        op.drop_table("universe_members", schema="md")

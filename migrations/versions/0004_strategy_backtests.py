"""advisor.strategy_backtests: reports of the 5-style strategy library

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-07
"""

from collections.abc import Sequence

from alembic import op

from retcom_market.advisor.db import StrategyBacktest

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    StrategyBacktest.__table__.create(bind=op.get_bind(), checkfirst=True)  # type: ignore[attr-defined]


def downgrade() -> None:
    StrategyBacktest.__table__.drop(bind=op.get_bind(), checkfirst=True)  # type: ignore[attr-defined]

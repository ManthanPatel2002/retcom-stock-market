"""paper trades: mark-to-market of open trades (mark_price, mark_at, mark_pnl) for the daily loss
stop, which now counts realized + open loss + charges (M1 §5.5). Additive, nullable columns.

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-12
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = "advisor"


def _cols() -> tuple[sa.Column[object], ...]:
    return (
        sa.Column("mark_price", sa.Numeric(), nullable=True),
        sa.Column("mark_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("mark_pnl", sa.Numeric(), nullable=True),
    )


def _have() -> set[str]:
    insp = sa.inspect(op.get_bind())
    return {c["name"] for c in insp.get_columns("paper_trades", schema=SCHEMA)}


def upgrade() -> None:
    # 0002 builds tables from the current ORM, so a fresh database already has these columns
    have = _have()
    for c in _cols():
        if c.name not in have:
            op.add_column("paper_trades", c, schema=SCHEMA)


def downgrade() -> None:
    have = _have()
    for c in reversed(_cols()):
        if c.name in have:
            op.drop_column("paper_trades", c.name, schema=SCHEMA)

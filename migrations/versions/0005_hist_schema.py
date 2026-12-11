"""hist schema: 15-year history store (securities, candles, corporate actions, membership,
fundamentals, calendar, jobs) + derived timeframes

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-07
"""

from collections.abc import Sequence

from alembic import op

from retcom_market.hist import ddl
from retcom_market.hist.db import SCHEMA, metadata

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS timescaledb")
    op.execute(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}")
    metadata.create_all(bind=op.get_bind(), checkfirst=True)
    for sql in ddl.hypertable_sql() + ddl.view_sql() + ddl.rupee_view_sql():
        op.execute(sql)


def downgrade() -> None:
    for sql in ddl.drop_derived_sql():
        op.execute(sql)
    metadata.drop_all(bind=op.get_bind(), checkfirst=True)
    op.execute(f"DROP SCHEMA IF EXISTS {SCHEMA}")

"""md schema: instruments, candles (Timescale hypertables), chain snapshots, sync state

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-05
"""

from collections.abc import Sequence

from alembic import op

from retcom_market.md.db import HYPERTABLES, SCHEMA, metadata

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS timescaledb")
    op.execute(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}")
    metadata.create_all(bind=op.get_bind(), checkfirst=True)
    for table, chunk in HYPERTABLES.items():
        op.execute(
            f"SELECT create_hypertable('{SCHEMA}.{table}', by_range('ts', INTERVAL '{chunk}'),"
            " if_not_exists => TRUE, migrate_data => TRUE)"
        )
    # Compress old candle chunks (research reads ranges; inserts are append-only).
    for table, seg in (("candles_1m", "token,exchange"), ("chain_snapshots", "underlying")):
        op.execute(
            f"ALTER TABLE {SCHEMA}.{table} SET (timescaledb.compress,"
            f" timescaledb.compress_segmentby = '{seg}')"
        )
        op.execute(
            f"SELECT add_compression_policy('{SCHEMA}.{table}', INTERVAL '14 days',"
            " if_not_exists => TRUE)"
        )


def downgrade() -> None:
    metadata.drop_all(bind=op.get_bind(), checkfirst=True)
    op.execute(f"DROP SCHEMA IF EXISTS {SCHEMA}")

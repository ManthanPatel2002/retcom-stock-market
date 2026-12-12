"""lifecycle correction (M1): versions marked approved without recorded gate evidence -> paper

Before M1 the five bootstrap templates started as ``approved`` without passing any promotion gate.
An approved version must now carry evidence (backtest gates passed AND Gate 6 passed). This data
migration moves every approved version that lacks that evidence to ``paper`` (= unvalidated) and
logs each move in ``advisor.changes``. No row is deleted; versions with evidence are untouched.
Downgrade restores exactly the rows this migration moved (marked by their status note).

Frozen definitions: plain ``sa.table`` columns, not the live ORM models.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-12
"""

from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = "advisor"
MARK = "M1 lifecycle correction: was approved without recorded gate evidence; unvalidated paper"

versions_t = sa.table(
    "strategy_versions",
    sa.column("strategy_id", sa.String),
    sa.column("version", sa.Integer),
    sa.column("status", sa.String),
    sa.column("metrics", sa.JSON),
    sa.column("status_at", sa.DateTime(timezone=True)),
    sa.column("status_note", sa.String),
    schema=SCHEMA,
)
changes_t = sa.table(
    "changes",
    sa.column("created_at", sa.DateTime(timezone=True)),
    sa.column("kind", sa.String),
    sa.column("target", sa.String),
    sa.column("hypothesis", sa.String),
    sa.column("before", sa.JSON),
    sa.column("after", sa.JSON),
    sa.column("before_metrics", sa.JSON),
    sa.column("after_metrics", sa.JSON),
    sa.column("status", sa.String),
    sa.column("evidence", sa.JSON),
    schema=SCHEMA,
)


def _has_evidence(metrics: Any) -> bool:
    m = metrics if isinstance(metrics, dict) else {}
    return m.get("passed_backtest_gates") is True and m.get("gate6_passed") is True


def _move(frm: str, to: str, rows: list[Any], note: str, why: str) -> None:
    bind = op.get_bind()
    now = datetime.now(UTC)
    for r in rows:
        bind.execute(
            versions_t.update()
            .where(
                versions_t.c.strategy_id == r.strategy_id,
                versions_t.c.version == r.version,
                versions_t.c.status == frm,
            )
            .values(status=to, status_at=now, status_note=note[:300])
        )
        bind.execute(
            changes_t.insert().values(
                created_at=now,
                kind="strategy_status",
                target=f"{r.strategy_id} v{r.version}"[:60],
                hypothesis=why[:1000],
                before={"status": frm},
                after={"status": to, "actor": "migration 0007"},
                before_metrics={},
                after_metrics={},
                status="applied",
                evidence={},
            )
        )


def upgrade() -> None:
    bind = op.get_bind()
    rows = bind.execute(
        sa.select(versions_t.c.strategy_id, versions_t.c.version, versions_t.c.metrics).where(
            versions_t.c.status == "approved"
        )
    ).all()
    _move(
        "approved",
        "paper",
        [r for r in rows if not _has_evidence(r.metrics)],
        MARK,
        "M1: approval needs recorded gate evidence (backtest gates + Gate 6)",
    )


def downgrade() -> None:
    bind = op.get_bind()
    rows = bind.execute(
        sa.select(versions_t.c.strategy_id, versions_t.c.version).where(
            versions_t.c.status == "paper", versions_t.c.status_note == MARK
        )
    ).all()
    _move("paper", "approved", list(rows), "downgrade of migration 0007", "downgrade 0007")

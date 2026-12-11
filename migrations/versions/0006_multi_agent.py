"""multi-agent advisor: agent ownership on recs/versions/backtests, candidates, decisions,
agent status, research requests; strategy status values renamed (docs/agents/ARCHITECTURE.md §5.3)

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-10
"""

from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from alembic import op

from retcom_market.advisor.db import (
    SCHEMA,
    AgentCandidate,
    AgentStatus,
    Decision,
    ResearchRequest,
)
from retcom_market.agents.catalog import LEGACY
from retcom_market.agents.registry import ENGINE_STYLE, TIMEFRAME_HORIZON
from retcom_market.strategies.templates import REGISTRY

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NEW_TABLES = (AgentCandidate, Decision, AgentStatus, ResearchRequest)
# old strategy_versions.status -> new lifecycle status (and back for downgrade)
STATUS_MAP = {"active": "approved", "shadow": "paper", "paused": "suspended"}


def _owners() -> dict[str, str]:
    out = dict(LEGACY)
    out.update({s.id: s.agent for s in REGISTRY.values()})
    return out


def _add(table: str, cols: Sequence[sa.Column[Any]], index: Sequence[str] = ()) -> None:
    """Add only missing columns/indexes: 0002/0004 build tables from the current ORM, so a fresh
    database already has them while an existing one does not."""
    insp = sa.inspect(op.get_bind())
    have = {c["name"] for c in insp.get_columns(table, schema=SCHEMA)}
    have_ix = {i["name"] for i in insp.get_indexes(table, schema=SCHEMA)}
    missing = [c for c in cols if c.name not in have]
    want_ix = [c for c in index if f"ix_advisor_{table}_{c}" not in have_ix]
    if not missing and not want_ix:
        return
    with op.batch_alter_table(table, schema=SCHEMA) as b:
        for c in missing:
            b.add_column(c)
        for c in want_ix:
            b.create_index(f"ix_advisor_{table}_{c}", [c])


def upgrade() -> None:
    bind = op.get_bind()
    _add(
        "recommendations",
        [
            sa.Column("agent", sa.String(40), nullable=False, server_default=""),
            sa.Column("horizon", sa.String(12), nullable=False, server_default=""),
            sa.Column("instrument_kind", sa.String(8), nullable=False, server_default="equity"),
            sa.Column("decision_id", sa.String(36), nullable=True),
            sa.Column("published", sa.Boolean(), nullable=False, server_default=sa.true()),
        ],
        ("agent", "decision_id", "published"),
    )
    _add(
        "strategy_versions",
        [
            sa.Column("agent", sa.String(40), nullable=False, server_default=""),
            sa.Column("horizon", sa.String(12), nullable=False, server_default=""),
            sa.Column("status_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("status_note", sa.String(300), nullable=False, server_default=""),
        ],
        ("agent",),
    )
    _add(
        "strategy_backtests",
        [
            sa.Column("agent", sa.String(40), nullable=False, server_default=""),
            sa.Column("horizon", sa.String(12), nullable=False, server_default=""),
            sa.Column("strategy_version", sa.Integer(), nullable=True),
            sa.Column("split", sa.String(16), nullable=False, server_default=""),
        ],
        ("agent",),
    )
    for t in NEW_TABLES:
        t.__table__.create(bind=bind, checkfirst=True)  # type: ignore[attr-defined]

    md = sa.MetaData(schema=SCHEMA)
    recs = sa.Table("recommendations", md, autoload_with=bind)
    vers = sa.Table("strategy_versions", md, autoload_with=bind)
    bts = sa.Table("strategy_backtests", md, autoload_with=bind)
    for sid, agent in _owners().items():
        s = REGISTRY.get(sid)
        kind = ENGINE_STYLE[s.style][1] if s else "equity"
        bind.execute(
            recs.update().where(recs.c.strategy_id == sid).values(agent=agent, instrument_kind=kind)
        )
        horizon = ENGINE_STYLE[s.style][0] if s else ""
        bind.execute(
            vers.update().where(vers.c.strategy_id == sid).values(agent=agent, horizon=horizon)
        )
        bind.execute(
            bts.update().where(bts.c.strategy_id == sid).values(agent=agent, horizon=horizon)
        )
    for tf, horizon in TIMEFRAME_HORIZON.items():
        bind.execute(recs.update().where(recs.c.timeframe == tf).values(horizon=horizon))
    for old, new in STATUS_MAP.items():
        bind.execute(vers.update().where(vers.c.status == old).values(status=new))


def downgrade() -> None:
    bind = op.get_bind()
    md = sa.MetaData(schema=SCHEMA)
    vers = sa.Table("strategy_versions", md, autoload_with=bind)
    for old, new in STATUS_MAP.items():
        bind.execute(vers.update().where(vers.c.status == new).values(status=old))
    bind.execute(
        vers.update()
        .where(vers.c.status.in_(("candidate", "backtested")))
        .values(status="retired")
    )
    for t in reversed(NEW_TABLES):
        t.__table__.drop(bind=bind, checkfirst=True)  # type: ignore[attr-defined]
    insp = sa.inspect(bind)
    for table, cols in (
        ("strategy_backtests", ("split", "strategy_version", "horizon", "agent")),
        ("strategy_versions", ("status_note", "status_at", "horizon", "agent")),
        ("recommendations", ("published", "decision_id", "instrument_kind", "horizon", "agent")),
    ):
        ixs = {i["name"] for i in insp.get_indexes(table, schema=SCHEMA)}
        with op.batch_alter_table(table, schema=SCHEMA) as b:
            for ix in sorted(ixs):
                if any(ix.endswith(f"_{c}") for c in cols):
                    b.drop_index(ix)
            for c in cols:
                b.drop_column(c)

"""knowledge search manifest: advisor.kb_documents and advisor.kb_ingest_runs (advisor chat, M2).

Additive and idempotent: creates the two tables only if missing. Frozen column definitions (no model
imports). The Qdrant index they describe is derived data and can be rebuilt with ``bin/kb index
--full``.

Revision ID: 0009 Revises: 0008 Create Date: 2026-12-13
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = "advisor"


def _tables() -> set[str]:
    return set(sa.inspect(op.get_bind()).get_table_names(schema=SCHEMA))


def upgrade() -> None:
    have = _tables()
    if "kb_documents" not in have:
        op.create_table(
            "kb_documents",
            sa.Column("doc_id", sa.String(300), primary_key=True),
            sa.Column("kind", sa.String(16), nullable=False),
            sa.Column("source", sa.String(600), nullable=False),
            sa.Column("title", sa.String(300), nullable=False),
            sa.Column("sha256", sa.String(64), nullable=False),
            sa.Column("version", sa.Integer(), nullable=False),
            sa.Column("chunk_ids", sa.JSON(), nullable=False),
            sa.Column("embedding_model", sa.String(160), nullable=False),
            sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("review_by", sa.Date(), nullable=True),
            sa.Column("ingested_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("status", sa.String(12), nullable=False),
            sa.Column("issues", sa.JSON(), nullable=False),
            schema=SCHEMA,
        )
        op.create_index("ix_advisor_kb_documents_kind", "kb_documents", ["kind"], schema=SCHEMA)
    if "kb_ingest_runs" not in have:
        op.create_table(
            "kb_ingest_runs",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("kinds", sa.String(100), nullable=False),
            sa.Column("full", sa.Boolean(), nullable=False),
            sa.Column("status", sa.String(12), nullable=False),
            sa.Column("stats", sa.JSON(), nullable=False),
            sa.Column("error", sa.String(300), nullable=False),
            schema=SCHEMA,
        )


def downgrade() -> None:
    have = _tables()
    if "kb_ingest_runs" in have:
        op.drop_table("kb_ingest_runs", schema=SCHEMA)
    if "kb_documents" in have:
        op.drop_index("ix_advisor_kb_documents_kind", table_name="kb_documents", schema=SCHEMA)
        op.drop_table("kb_documents", schema=SCHEMA)

"""Migration integrity for the stock-market chain (Milestone B; workspace docs/MIGRATIONS.md).

Throwaway ``retcom_t_<hex>`` databases only (never the dev or live database). Covers: head ==
models (no silent drift), a full round trip from empty, an upgrade from the revision the live
database is at (0006) with representative rows kept, valid in-chain foreign keys, and the rule
that new migrations use frozen definitions.
"""

from __future__ import annotations

import ast
import re
from datetime import UTC, datetime
from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from sqlalchemy import create_engine, func, select, table, text
from test_migrations_m1 import BASE, _cfg, db_url

from retcom_market.advisor import db, store
from retcom_market.advisor.db import metadata as advisor_md
from retcom_market.advisor.models import RecommendationIn
from retcom_market.advisor.risk import load_risk_config
from retcom_market.advisor.rules import default_rules
from retcom_market.hist.db import metadata as hist_md
from retcom_market.md.db import metadata as md_md
from retcom_market.news.db import metadata as news_md

__all__ = ["db_url"]  # fixture
needs_db = pytest.mark.skipif(not BASE, reason="TEST_DATABASE_URL not set")
SCHEMAS = ("news", "advisor", "md", "hist")
METADATA = [news_md, advisor_md, md_md, hist_md]  # as migrations/env.py
LIVE_REVISION = "0006"  # where the live database is (docs/M1_CHECKPOINT.md)
LAST_ORM_DERIVED = 6  # 0002-0006 build tables from the live models; later ones must not
VERSIONS = Path(__file__).resolve().parents[1] / "migrations" / "versions"


def _include_name(name: str | None, type_: str, parent_names: object) -> bool:
    if type_ == "schema":
        return name in SCHEMAS
    return name != "alembic_version"


def _drift(url: str) -> list[object]:
    eng = create_engine(url)
    try:
        with eng.connect() as conn:
            ctx = MigrationContext.configure(
                conn,
                opts={
                    "include_schemas": True,
                    "include_name": _include_name,
                    "compare_type": True,
                    "target_metadata": METADATA,
                },
            )
            diffs = compare_metadata(ctx, METADATA)  # type: ignore[arg-type]  # list is accepted
    finally:
        eng.dispose()
    # create_hypertable() adds a "<table>_ts_idx" index on each Timescale hypertable by itself
    return [
        d
        for d in diffs
        if not (isinstance(d, tuple) and d[0] == "remove_index" and d[1].name.endswith("_ts_idx"))
    ]


def _counts(url: str) -> dict[str, int]:
    eng = create_engine(url)
    with eng.connect() as c:
        tables = c.execute(
            text("SELECT schemaname, tablename FROM pg_tables WHERE schemaname = ANY(:s)"),
            {"s": list(SCHEMAS)},
        ).all()
        out = {
            f"{s}.{t}": int(
                c.execute(select(func.count()).select_from(table(t, schema=s))).scalar_one()
            )
            for s, t in tables  # identifiers quoted by SQLAlchemy
            if t != "alembic_version"
        }
    eng.dispose()
    return out


@needs_db
def test_head_matches_the_models(db_url: str) -> None:
    command.upgrade(_cfg(db_url), "head")
    assert _drift(db_url) == []


@needs_db
def test_round_trip_from_empty(db_url: str) -> None:
    cfg = _cfg(db_url)
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")
    assert _counts(db_url) == {}
    command.upgrade(cfg, "head")
    assert _drift(db_url) == []


def _seed(url: str) -> None:
    now = datetime.now(UTC).replace(microsecond=0)
    with store.session_scope(url) as s:
        rid = store.new_run(s, "eod", now)
        snap = store.save_snapshot(
            s,
            kind="regime",
            source="test",
            as_of=now,
            run_id=rid,
            payload={"trend": "up", "vix": "13", "allowed_styles": {"long_breakout": "full"}},
        )
        store.save_snapshot(
            s, kind="news_check", source="test", as_of=now, run_id=rid, payload={"x": 1}
        )
        for sid, status, metrics in (
            ("swing_ft", "approved", {}),  # pre-M1 bootstrap approval without evidence
            ("proven", "approved", {"passed_backtest_gates": True, "gate6_passed": True}),
            ("swing_s2_breakout", "paper", {}),
        ):
            s.add(
                db.StrategyVersion(
                    strategy_id=sid, version=1, status=status, params={}, metrics=metrics
                )
            )
        s.flush()
        rec = RecommendationIn.model_validate(
            {
                "run_id": rid,
                "candidate": {
                    "strategy_id": "swing_s2_breakout",
                    "timeframe": "swing",
                    "instrument": {"exchange": "NSE", "symbol": "ABC", "segment": "delivery"},
                    "side": "buy",
                    "entry_type": "stop",
                    "entry": "480",
                    "stop_loss": "461.10",
                    "targets": [{"price": "518", "pct_qty": 100}],
                    "valid_until": now.replace(year=now.year + 1).isoformat(),
                    "atr": "12",
                    "holding_days_max": 20,
                    "snapshot_ids": [snap],
                    "as_of": now.isoformat(),
                    "impact_cost_pct": "0.01",
                },
                "reasons": {"technical": ["breakout"]},
                "knowledge_used": [
                    "knowledge/20-recommendation-playbooks/swing-positional-playbook.md#3"
                ],
                "invalidation": {"text": "close below 461", "rule": "CLOSE_BELOW(461)"},
                "votes": [{"agent": "technical-trader", "bias": "bull", "strength": "0.9"}],
                "regime": {"trend": "up"},
                "news_check": "none",
            }
        )
        out = store.submit(s, rec, load_risk_config(), default_rules(), now, source="advisor.cli")
        assert out["accepted"], out


# Tables that migrations after LIVE_REVISION create (with their row counts after the upgrade).
NEW_SINCE_LIVE = {
    "advisor.kb_documents": 0,  # 0009 index manifest
    "advisor.kb_ingest_runs": 0,
    "md.provider_status": 0,  # 0010 data gateway
    "md.data_coverage": 0,
    "md.universe_members": 0,  # 0011 scanner
    "advisor.scan_runs": 0,
    "advisor.opportunities": 0,
    "advisor.opportunity_events": 0,
    "advisor.jobs": 0,  # 0012 job queue
    "advisor.job_workers": 0,
    "advisor.calibration_reports": 0,  # 0013 calibration
    "advisor.research_sessions": 0,  # 0014 manual research sessions
    "advisor.research_stages": 0,
    "advisor.research_events": 0,
    "advisor.research_hypotheses": 0,
    "advisor.llm_calls": 0,
}


@needs_db
def test_upgrade_from_the_live_revision_keeps_every_row(db_url: str) -> None:
    """Head -> downgrade to the live revision (the live schema: no 0007/0008 changes) -> head."""
    cfg = _cfg(db_url)
    command.upgrade(cfg, "head")
    _seed(db_url)
    command.downgrade(cfg, LIVE_REVISION)
    before = _counts(db_url)
    assert before["advisor.recommendations"] == 1 and before["advisor.strategy_versions"] == 3
    command.upgrade(cfg, "head")
    after = _counts(db_url)
    assert after.pop("advisor.changes") == before.pop("advisor.changes") + 1  # 0007 audit row
    added = {k: after.pop(k) for k in set(after) - set(before)}
    assert added == NEW_SINCE_LIVE  # tables created after the live revision start empty
    assert after == before  # nothing deleted, nothing duplicated
    eng = create_engine(db_url)
    with eng.connect() as c:
        st = dict(
            c.execute(text("SELECT strategy_id, status FROM advisor.strategy_versions")).all()
        )
    eng.dispose()
    assert st == {"swing_ft": "paper", "proven": "approved", "swing_s2_breakout": "paper"}
    assert _drift(db_url) == []


@needs_db
def test_foreign_keys_are_valid_and_stay_inside_the_chain(db_url: str) -> None:
    command.upgrade(_cfg(db_url), "head")
    eng = create_engine(db_url)
    with eng.connect() as c:
        rows = c.execute(
            text(
                "SELECT n1.nspname, n2.nspname, con.convalidated FROM pg_constraint con "
                "JOIN pg_class c1 ON c1.oid = con.conrelid "
                "JOIN pg_namespace n1 ON n1.oid = c1.relnamespace "
                "JOIN pg_class c2 ON c2.oid = con.confrelid "
                "JOIN pg_namespace n2 ON n2.oid = c2.relnamespace "
                "WHERE con.contype = 'f' AND n1.nspname = ANY(:s)"
            ),
            {"s": list(SCHEMAS)},
        ).all()
    eng.dispose()
    assert rows, "expected foreign keys"
    assert all(valid and dst in SCHEMAS for _, dst, valid in rows), rows


def test_new_migrations_use_frozen_definitions() -> None:
    """Applied migrations stay as they are; from 0007 on, no live-model imports or create_all
    (the table would silently follow later model edits). 0007 and 0008 already comply."""
    seen = 0
    for path in sorted(VERSIONS.glob("*.py")):
        m = re.match(r"(\d{4})_", path.name)
        if m is None or int(m.group(1)) <= LAST_ORM_DERIVED:
            continue
        seen += 1
        src = path.read_text()
        assert "create_all(" not in src and "drop_all(" not in src, path.name
        for n in ast.walk(ast.parse(src)):
            if isinstance(n, ast.ImportFrom) and (n.module or "").startswith("retcom_market"):
                pytest.fail(f"{path.name} imports {n.module}: freeze the columns instead")
    assert seen >= 2

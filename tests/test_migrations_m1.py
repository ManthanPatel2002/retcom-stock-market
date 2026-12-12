"""M1 migrations (0007, 0008) on a real, throwaway Postgres database (needs TEST_DATABASE_URL).

The test creates its own database next to TEST_DATABASE_URL and drops it afterwards, so it never
touches existing data.
"""

from __future__ import annotations

import json
import os
import secrets
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, make_url, text

BASE = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not BASE, reason="TEST_DATABASE_URL not set")
ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def db_url() -> Iterator[str]:
    assert BASE
    name = f"retcom_t_{secrets.token_hex(6)}"
    admin = create_engine(BASE, isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(text(f'CREATE DATABASE "{name}"'))  # generated hex name, safe to quote
    url = make_url(BASE).set(database=name).render_as_string(hide_password=False)
    try:
        yield url
    finally:
        with admin.connect() as c:
            c.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()


def _cfg(url: str) -> Config:
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    cfg.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    return cfg


def test_0007_moves_unevidenced_approvals_to_paper_and_back(db_url: str) -> None:
    cfg = _cfg(db_url)
    command.upgrade(cfg, "0006")
    eng = create_engine(db_url)
    ins = text(
        "INSERT INTO advisor.strategy_versions (strategy_id, version, status, params, metrics, "
        "agent, horizon, created_at, status_at, status_note) VALUES (:sid, 1, 'approved', '{}', "
        "CAST(:m AS json), 'x', 'swing', now(), now(), 'bootstrap')"
    )
    with eng.begin() as c:
        c.execute(ins, {"sid": "swing_ft", "m": "{}"})
        c.execute(
            ins,
            {
                "sid": "proven",
                "m": json.dumps({"passed_backtest_gates": True, "gate6_passed": True}),
            },
        )
    command.upgrade(cfg, "0007")
    with eng.connect() as c:
        st = dict(
            c.execute(text("SELECT strategy_id, status FROM advisor.strategy_versions")).all()
        )
        log = c.execute(text("SELECT target, after FROM advisor.changes")).all()
    assert st == {"swing_ft": "paper", "proven": "approved"}
    assert [(t, a["status"]) for t, a in log] == [("swing_ft v1", "paper")]
    command.downgrade(cfg, "0006")
    with eng.connect() as c:
        st = dict(
            c.execute(text("SELECT strategy_id, status FROM advisor.strategy_versions")).all()
        )
    assert st == {"swing_ft": "approved", "proven": "approved"}
    eng.dispose()


def test_0008_adds_and_drops_paper_trade_marks(db_url: str) -> None:
    cfg = _cfg(db_url)
    command.upgrade(cfg, "0008")
    eng = create_engine(db_url)
    q = text(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_schema = 'advisor' AND table_name = 'paper_trades' "
        "AND column_name IN ('mark_price', 'mark_at', 'mark_pnl')"
    )
    with eng.connect() as c:
        assert sorted(r[0] for r in c.execute(q)) == ["mark_at", "mark_pnl", "mark_price"]
    command.downgrade(cfg, "0007")
    with eng.connect() as c:
        assert list(c.execute(q)) == []
    command.upgrade(cfg, "0008")  # existing database without the columns: they are added
    with eng.connect() as c:
        assert len(list(c.execute(q))) == 3
    eng.dispose()

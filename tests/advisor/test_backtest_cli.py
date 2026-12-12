"""`advisor backtest --dry-run` reports evidence without touching the strategy registry."""

import argparse
import json
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from sqlalchemy import select

from retcom_market.advisor import backtest as bt
from retcom_market.advisor import cli, db, store


@pytest.fixture
def s(tmp_path):
    with store.session_scope(f"sqlite:///{tmp_path / 't.db'}") as sess:
        yield sess


@pytest.fixture
def fake_engine(monkeypatch):
    monkeypatch.setattr(cli, "_universe_hist", lambda: ({}, datetime(2026, 12, 4, tzinfo=UTC), {}))
    trades = [
        bt.Trade(
            "INFY", "swing_s1_pullback", i, Decimal("1") if i % 2 else Decimal("-1"), Decimal("10")
        )
        for i in range(10)
    ]
    monkeypatch.setattr(bt, "run_swing", lambda *a, **k: trades)


def run(s, capsys, dry: bool) -> dict:
    assert cli.cmd_backtest(s, argparse.Namespace(step=5, dry_run=dry)) == 0
    return json.loads(capsys.readouterr().out)


def test_dry_run_does_not_register(s, capsys, fake_engine):
    out = run(s, capsys, dry=True)
    assert out["dry_run"] is True and out["total_trades"] == 10
    assert out["setups"]["swing_s1_pullback"]["passed_backtest_gates"] is False  # n < 100
    assert out["setups"]["swing_s1_pullback"]["provenance"]["rules_version"].startswith("sha256:")
    assert s.scalars(select(db.StrategyVersion)).all() == []


def test_normal_run_registers_versions(s, capsys, fake_engine):
    out = run(s, capsys, dry=False)
    assert out["dry_run"] is False
    rows = s.scalars(select(db.StrategyVersion)).all()
    assert {r.strategy_id for r in rows} == {"swing_s1_pullback", "swing_s2_breakout"}
    assert all(r.status == "backtested" for r in rows)

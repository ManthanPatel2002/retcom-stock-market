"""Strategy Lab decisions (`advisor change accept|reject`), variant ledger and PBO wiring."""

import argparse
import json
from decimal import Decimal

import pytest
from sqlalchemy import select

from retcom_market.advisor import backtest as bt
from retcom_market.advisor import cli, db, store


@pytest.fixture
def s(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "CHANGELOG", tmp_path / "CHANGELOG-advisor.md")
    with store.session_scope(f"sqlite:///{tmp_path / 't.db'}") as sess:
        yield sess


def change(s, status: str) -> db.Change:
    c = db.Change(
        kind="swing_params",
        target="swing",
        hypothesis="tighter RSI band",
        before={"rsi_lo": "40"},
        after={"rsi_lo": "42"},
        status=status,
        after_metrics={"passed_backtest_gates": True},
    )
    s.add(c)
    s.flush()
    return c


def decide(s, capsys, cid: int, verb: str) -> tuple[int, dict]:
    code = cli.cmd_change(s, argparse.Namespace(change_cmd=verb, id=cid, step=5))
    out = capsys.readouterr()
    return code, json.loads(out.out) if code == 0 else {"error": out.err or out.out}


def test_accept_moves_to_paper_testing_not_active(s, capsys, tmp_path):
    c = change(s, "shadow")
    code, out = decide(s, capsys, c.id, "accept")
    assert code == 0 and out["status"] == "paper_testing" and out["version"] == 1
    v = s.scalars(select(db.StrategyVersion)).one()
    assert v.status == "shadow" and v.params == {"rsi_lo": "42"}
    assert "ACCEPTED" in (tmp_path / "CHANGELOG-advisor.md").read_text()


@pytest.mark.parametrize("status", ["proposed", "backtest_failed", "rejected", "paper_testing"])
def test_accept_requires_passed_backtest(s, capsys, status):
    c = change(s, status)
    code, _ = decide(s, capsys, c.id, "accept")
    assert code != 0 and c.status == status
    assert s.scalars(select(db.StrategyVersion)).all() == []


def test_reject(s, capsys):
    c = change(s, "backtest_failed")
    code, out = decide(s, capsys, c.id, "reject")
    assert code == 0 and out["status"] == "rejected"
    code, _ = decide(s, capsys, c.id, "reject")
    assert code != 0  # final


def test_variants_tried_counts_every_proposal(s):
    assert cli._variants_tried(s) == 1
    change(s, "proposed")
    change(s, "rejected")
    assert cli._variants_tried(s) == 3


def tr(day: int, r: str) -> bt.Trade:
    return bt.Trade("X", "swing_s1_pullback", day, Decimal(r), Decimal(0))


def test_period_matrix_and_pbo():
    m = bt.period_matrix([[tr(0, "1"), tr(15, "2")], [tr(15, "-1")]], periods=16)
    assert m[0][0] == 1.0 and m[0][15] == 2.0 and m[1][15] == -1.0 and len(m[1]) == 16
    assert bt.pbo_of([[tr(0, "1")]]) is None and bt.pbo_of([[tr(0, "1")], []]) is None
    good = [tr(i, "1") for i in range(64)]
    flat = [tr(i, "0") for i in range(64)]
    assert bt.pbo_of([good, flat]) == 0.0


def test_gates_report_robustness_and_not_run():
    trades = [tr(i, "1" if i % 2 else "-1") for i in range(10)]
    g = bt.gates(trades)
    assert g["passed_backtest_gates"] is False
    assert "gate6_paper_shadow" in g["gates_not_run"] and "gate5_monte_carlo" in g["gates_not_run"]
    assert g["robustness"]["trades"] == 3

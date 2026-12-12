"""Promotion gates and version evaluation (fake runner: no market data needed)."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import select

from retcom_market.advisor import db, store
from retcom_market.agents import backtest as abt
from retcom_market.agents import gates, lifecycle
from retcom_market.strategies.base import Strategy
from retcom_market.strategies.templates import REGISTRY

D = Decimal
MC_OK = {"monte_carlo": {"p_ruin": 0.001}}


def rep(n: int, e: float, pf: float, dd: float = 0.05, **kw: Any) -> dict[str, Any]:
    return {"trades": n, "expectancy_r": e, "profit_factor": pf, "max_dd": dd, "gates": MC_OK, **kw}


@pytest.fixture
def s(tmp_path):  # type: ignore[no-untyped-def]
    with store.session_scope(f"sqlite:///{tmp_path / 't.db'}") as sess:
        yield sess


def test_split_matches_engine_holdout() -> None:
    from retcom_market.strategies.engine import HOLDOUT_START

    sp = gates.split()
    assert sp["develop"][1] < sp["validate"][0] <= sp["validate"][1] < sp["test"][0]
    assert sp["test"][0] == HOLDOUT_START


def test_backtest_gates_pass_and_each_failure() -> None:
    good = gates.backtest_gates(rep(150, 0.3, 1.6), rep(60, 0.2, 1.5), "swing", pbo=0.1)
    assert good.passed and good.reasons == ()
    cases = [
        (rep(50, 0.3, 1.6), rep(60, 0.2, 1.5), "trades"),
        (rep(150, 0.05, 1.6), rep(60, 0.2, 1.5), "in-sample expectancy"),
        (rep(150, 0.3, 1.6), rep(60, 0.1, 1.5), "out-of-sample expectancy"),
        (rep(150, 0.3, 1.6), rep(60, 0.2, 1.2), "out-of-sample PF"),
        (rep(150, 0.3, 1.6), rep(60, 0.2, 1.5, dd=0.12), "drawdown"),
        (rep(150, 0.3, 1.6), {**rep(60, 0.2, 1.5), "gates": {}}, "Monte Carlo"),
    ]
    for is_, oos, word in cases:
        v = gates.backtest_gates(is_, oos, "swing", pbo=0.1)
        assert not v.passed and any(word in r for r in v.reasons), (word, v.reasons)
    assert not gates.backtest_gates(rep(150, 0.3, 1.6), rep(60, 0.2, 1.5), "swing", 0.5).passed
    lt = gates.backtest_gates(rep(35, 0.3, 1.6), rep(20, 0.2, 1.5), "long_term", pbo=0.1)
    assert lt.passed  # long-term needs fewer trades
    syn = gates.backtest_gates(rep(150, 0.3, 1.6, synthetic=True), rep(60, 0.2, 1.5), "swing", 0.1)
    assert syn.passed and any("synthetic" in n for n in syn.notes)
    no_pbo = gates.backtest_gates(rep(150, 0.3, 1.6), rep(60, 0.2, 1.5), "swing")
    assert not no_pbo.passed and any("Gate 4 not run" in r for r in no_pbo.reasons)


def test_gate6_and_drift() -> None:
    win = [D("0.5")] * 20 + [D("-0.3")] * 15  # expectancy ≈ 0.157R over 35 trades
    ok = gates.gate6(win, 25, D("0.16"))
    assert ok.passed, ok.reasons
    assert not gates.gate6(win[:10], 25, D("0.16")).passed
    assert not gates.gate6(win, 10, D("0.16")).passed
    assert not gates.gate6(win, 25, D("0.5")).passed  # far from the backtest
    assert not gates.gate6(win, 25, None).passed
    losing = [D("-0.5")] * 15 + [D("0.4")] * 10
    assert gates.drifted(losing, D("0.3")) is not None
    assert gates.drifted(losing[:10], D("0.3")) is None  # too few trades to judge
    assert gates.drifted(win, D("0.16")) is None


class FakeRunner:
    def __init__(self, reps: Mapping[str, dict[str, Any]]) -> None:
        self.reps = reps
        self.calls: list[tuple[date, date, bool]] = []

    def report(
        self, strat: Strategy, start: date, end: date, params: Mapping[str, Decimal], final: bool
    ) -> tuple[dict[str, Any], int]:
        self.calls.append((start, end, final))
        split = "test" if final else ("develop" if end <= date(2023, 6, 30) else "validate")
        r = self.reps[split]
        return r, int(r["trades"])


def test_evaluate_version_moves_candidate_to_backtested(s: Any) -> None:
    strat = REGISTRY["tech_orb"]
    lifecycle.ensure_versions(s, strat)
    v = lifecycle.versions(s, "tech_orb")[0]
    assert v.status == "candidate"
    run = FakeRunner({"develop": rep(150, 0.3, 1.6), "validate": rep(60, 0.2, 1.5)})
    out = abt.evaluate_version(s, run, strat, v.version, first_day=date(2021, 1, 1), pbo=0.1)
    assert out["passed"] and out["moved_to"] == "backtested"
    assert run.calls[0][0] == date(2021, 1, 1)  # start clipped to the first day with data
    assert all(not c[2] for c in run.calls)  # test window not read
    rows = s.scalars(select(db.StrategyBacktest)).all()
    assert {r.split for r in rows} == {"develop", "validate"}
    assert all(r.agent == "technical-trader" and r.strategy_version == v.version for r in rows)
    assert v.metrics["out_of_sample"]["max_drawdown_pct"] == 5.0
    assert v.metrics["out_of_sample"]["n"] == 60  # evidence lookup in store.submit reads "n"


def test_evaluate_version_failure_keeps_candidate_and_logs_reasons(s: Any) -> None:
    strat = REGISTRY["news_results_drift"]
    lifecycle.ensure_versions(s, strat)
    v = lifecycle.versions(s, strat.id)[0]
    run = FakeRunner({"develop": rep(150, 0.3, 1.6), "validate": rep(60, -0.1, 0.8)})
    out = abt.evaluate_version(s, run, strat, v.version, pbo=0.1)
    assert not out["passed"] and out["moved_to"] is None and v.status == "candidate"
    assert v.metrics["gate_reasons"]


def test_bootstrap_starts_unvalidated_and_is_not_moved_by_backtest(s: Any) -> None:
    strat = REGISTRY["swing_ft"]
    lifecycle.ensure_versions(s, strat)
    v = lifecycle.versions(s, "swing_ft")[0]
    run = FakeRunner({"develop": rep(150, 0.3, 1.6), "validate": rep(60, 0.2, 1.5)})
    out = abt.evaluate_version(s, run, strat, v.version, pbo=0.1)
    assert out["moved_to"] is None and v.status == "paper"  # passing gates never self-approves
    assert lifecycle.validation_label(v.status) == "unvalidated"
    assert v.metrics["data_range"]["develop"] and "provenance" in v.metrics  # fake runner: {}


def test_propose_new_version_is_candidate(s: Any) -> None:
    strat = REGISTRY["tech_pullback"]
    lifecycle.ensure_versions(s, strat)
    v = lifecycle.new_version(s, strat, {"rs_min": D(80)}, status="candidate", note="tighter RS")
    assert v.status == "candidate" and v.params["rs_min"] in ("80", 80, D(80))
    with pytest.raises(ValueError):
        lifecycle.new_version(s, strat, {"rs_min": D(99)}, status="candidate", note="out of range")

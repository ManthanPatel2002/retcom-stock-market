"""Weekly improvement and the scoreboard: proposals only, honest wording, the user decides."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest

from retcom_market.advisor import store
from retcom_market.agents import improve, lifecycle, scoreboard
from retcom_market.agents.service import _turns
from retcom_market.strategies.base import defaults
from retcom_market.strategies.templates import REGISTRY

from .test_review import trades

D = Decimal
NOW = datetime(2026, 12, 26, 14, 30, tzinfo=UTC)  # a Saturday
SID = "tech_pullback"
CFG = improve.config()


@pytest.fixture
def s(tmp_path):  # type: ignore[no-untyped-def]
    with store.session_scope(f"sqlite:///{tmp_path / 't.db'}") as sess:
        yield sess


def result(e_in: str, e_out: str, n: int = 60, passed: bool = False) -> dict[str, Any]:
    return {
        "in_sample": {"trades": n, "expectancy_r": e_in},
        "out_of_sample": {"trades": n, "expectancy_r": e_out, "profit_factor": 1.3},
        "evaluated_at": NOW.isoformat(),
        "passed_backtest_gates": passed,
    }


def on_paper(s: Any, sid: str = SID, **m: Any) -> Any:
    lifecycle.ensure_versions(s, REGISTRY[sid], now=NOW - timedelta(days=60))
    row = lifecycle.versions(s, sid)[-1]
    row.metrics = m or result("0.05", "0.10")
    return lifecycle.move(s, sid, 1, "paper", actor="user", note="trial",
                          now=NOW - timedelta(days=60))  # fmt: skip


def test_paper_trial_is_the_users_move_and_stays_unvalidated(s: Any) -> None:
    lifecycle.ensure_versions(s, REGISTRY[SID])
    with pytest.raises(lifecycle.LifecycleError, match="user"):
        lifecycle.move(s, SID, 1, "paper", actor="engine", note="no")
    row = lifecycle.move(s, SID, 1, "paper", actor="user", note="yes")
    assert lifecycle.validation_label(row.status) == "unvalidated"
    with pytest.raises(lifecycle.LifecycleError, match="cannot approve"):
        lifecycle.move(s, SID, 1, "approved", actor="user", note="too soon")


def test_two_versions_run_side_by_side_and_take_turns(s: Any) -> None:
    on_paper(s)
    strat = REGISTRY[SID]
    for hold in ("25", "15"):
        lifecycle.new_version(s, strat, {**defaults(strat), "hold": D(hold)}, status="candidate",
                              note="x")  # fmt: skip
    lifecycle.move(s, SID, 2, "paper", actor="user", note="challenger")
    with pytest.raises(lifecycle.LifecycleError, match="retire one first"):
        lifecycle.move(s, SID, 3, "paper", actor="user", note="third")
    vs = lifecycle.trading_versions(s, strat)
    assert sorted(v.version for v in vs) == [1, 2]
    a, b = NOW.date(), NOW.date() + timedelta(days=1)
    assert _turns(vs, a)[0].version != _turns(vs, b)[0].version


def test_plan_makes_new_candidates_once_a_week_and_never_trades_them(s: Any) -> None:
    on_paper(s)
    out = improve.plan(s, NOW)
    mine = [x for x in out["new"] if x["strategy_id"] == SID]
    assert len(mine) == CFG.variants and out["week"] == "2026-W52"
    new = [v for v in lifecycle.versions(s, SID) if v.version > 1]
    assert {v.status for v in new} == {"candidate"}
    assert all(v.params != lifecycle.versions(s, SID)[-1].params for v in new)
    fo = [t for t in out["tests"] if t.universe == "fo"]
    assert {(t.strategy_id, t.version) for t in fo} == {(SID, 2), (SID, 3)}
    assert improve.Test(SID, 1, "wide") in out["tests"]
    again = improve.plan(s, NOW)
    assert again["new"] == [] and SID in again["skipped"]
    later = improve.plan(s, NOW + timedelta(days=7))
    assert later["skipped"][SID] == "a new version is still waiting for its backtest"


def test_plan_leaves_healthy_and_untested_strategies_alone(s: Any) -> None:
    on_paper(s, **result("0.3", "0.3", passed=True))
    lifecycle.ensure_versions(s, REGISTRY["tech_trend_hold"])  # candidate, never on paper
    assert improve.plan(s, NOW)["new"] == []


def test_losing_on_paper_is_more_urgent_than_a_failed_gate(s: Any) -> None:
    v = on_paper(s, **result("0.3", "0.3", passed=True))
    trades(s, SID, 1, ["-1"] * 12, NOW - timedelta(days=50))
    code, why = improve.need(s, [v], CFG) or (9, "")
    assert code == 1 and "-1.00R" in why


def test_variants_stay_in_range_and_are_repeatable() -> None:
    strat = REGISTRY[SID]
    base = defaults(strat)
    a = improve.variants(strat, base, [base], None, 5, "2026-W52")
    assert a == improve.variants(strat, base, [base], None, 5, "2026-W52")
    for p, _ in a:
        assert sum(p[k] != base[k] for k in base) == 1
        assert all(x.lo <= p[x.name] <= x.hi for x in strat.params)
    chosen = {k: str(v) for k, v in a[0][0].items()}
    assert "walk-forward" in improve.variants(strat, base, [base], chosen, 1, "w")[0][1]
    assert improve.variants(strat, base, [base], {"nonsense": "1"}, 1, "w")  # bad data ignored


def test_paper_winner_needs_trades_and_a_clear_gap() -> None:
    lo, hi = [D("-0.5"), D("0.1")] * 20, [D("0.9"), D("1.5")] * 20
    assert improve.paper_winner(lo, hi, 30) == "new_better"
    assert improve.paper_winner(hi, lo, 30) == "old_better"
    assert improve.paper_winner(lo, lo, 30) == "no_clear_difference"
    assert improve.paper_winner(lo[:5], hi, 30) == "not_enough_trades"


@pytest.mark.parametrize(
    ("m", "code"),
    [
        ({}, "waiting"),
        (result("0.2", "0.3"), "try_on_paper"),
        (result("0.2", "0.05"), "worse"),
        (result("-0.1", "0.3"), "worse"),
        (result("0.2", "0.9", n=8), "too_few_trades"),
    ],
)
def test_verdict_words(s: Any, m: dict[str, Any], code: str) -> None:
    cur = on_paper(s)
    strat = REGISTRY[SID]
    new = lifecycle.new_version(s, strat, {**defaults(strat), "hold": D(25)}, status="candidate",
                                note="x", metrics=m)  # fmt: skip
    assert improve.verdict(s, cur, new)["code"] == code


def test_light_never_says_good_before_enough_trades() -> None:
    def p(n: int, r: str) -> dict[str, Any]:
        return {"closed": n, "avg_r": r}

    bt = {"avg_r": "0.40"}
    assert scoreboard.light("paper", p(3, "2"), bt)[0] == "wait"
    assert scoreboard.light("paper", p(25, "0.5"), bt)[0] == "wait"
    assert scoreboard.light("paper", p(25, "-0.1"), bt)[0] == "bad"
    assert scoreboard.light("paper", p(40, "0.1"), bt)[0] == "warn"
    assert scoreboard.light("paper", p(40, "0.4"), bt)[0] == "good"
    assert scoreboard.light("candidate", p(0, "0"), None)[0] == "idle"
    assert scoreboard.light("suspended", p(40, "0.4"), bt)[0] == "bad"


def test_paper_totals_include_losers(s: Any) -> None:
    on_paper(s)
    trades(s, SID, 1, ["2", "-1", "-1"], NOW - timedelta(days=20))
    x = scoreboard._paper_json(scoreboard.paper(s)[(SID, 1)])
    assert (x["closed"], x["wins"], x["avg_r"], x["net_inr"]) == (3, 1, "0.00", "0.00")
    assert x["win_rate_pct"] == "33.3"

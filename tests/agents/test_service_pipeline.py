"""scan -> agent review -> consensus -> submit -> leader + agent books (SQLite, fake signals)."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import select

from retcom_market.advisor import db, store
from retcom_market.advisor.models import AgentReport
from retcom_market.advisor.risk import load_risk_config
from retcom_market.advisor.rules import default_rules
from retcom_market.agents import lifecycle, service
from retcom_market.strategies.base import Signal, Strategy
from retcom_market.strategies.templates import REGISTRY as REG

from .lifecycle_helpers import approve

D = Decimal
NOW = datetime.now(UTC).replace(microsecond=0)
CFG = load_risk_config()
R = default_rules()
K = "knowledge/20-recommendation-playbooks/swing-positional-playbook.md"


@pytest.fixture
def s(tmp_path):  # type: ignore[no-untyped-def]
    with store.session_scope(f"sqlite:///{tmp_path / 't.db'}") as sess:
        yield sess


def setup_run(s: Any, mode: str = "normal", regime_at: datetime = NOW) -> str:
    rid = store.new_run(s, "eod", NOW)
    store.save_snapshot(
        s,
        kind="regime",
        source="t",
        as_of=regime_at,
        run_id=rid,
        payload={
            "trend": "up",
            "vix": "13",
            "allowed_styles": {"long_breakout": "full", "long_term_add": "full"},
        },
    )
    store.save_snapshot(
        s, kind="news_check", source="t", as_of=NOW, run_id=rid, payload={"event_mode": mode}
    )
    return rid


def sig(sym: str, side: str = "buy") -> Signal:
    long = side == "buy"
    e = D(480)
    st = D("461.10") if long else D("498.90")
    t1, t2 = (D(518), D(537)) if long else (D(442), D(423))
    return Signal(
        sym,
        side,
        "stop",
        e,
        st,
        ((t1, 50), (t2, 50)),
        3,
        20,
        "delivery",
        ("52-week high on 2x volume",),
    )  # type: ignore[arg-type]


class Fake:
    def __init__(self, sigs: Mapping[str, list[Signal]]) -> None:
        self.sigs = sigs
        self.calls: list[tuple[str, dict[str, Decimal]]] = []

    def run(self, strat: Strategy, params: Mapping[str, Decimal]) -> service.SourceResult:
        self.calls.append((strat.id, dict(params)))

        def build(x: Signal, snap: str) -> dict[str, Any]:
            return {
                "strategy_id": strat.id,
                "timeframe": "swing",
                "instrument": {
                    "exchange": "NSE",
                    "symbol": x.symbol,
                    "segment": "delivery",
                    "sector": "it",
                },
                "side": x.side,
                "entry_type": x.entry_type,
                "entry": str(x.entry),
                "stop_loss": str(x.stop),
                "targets": [{"price": str(p), "pct_qty": q} for p, q in x.targets],
                "valid_until": (NOW + timedelta(days=3)).isoformat(),
                "atr": "12",
                "holding_days_max": 20,
                "snapshot_ids": [snap],
                "as_of": NOW.isoformat(),
                "impact_cost_pct": "0.01",
            }

        return service.SourceResult(NOW, self.sigs.get(strat.id, []), build, {"news_mode": "proxy"})


def test_scan_bootstraps_versions_and_stores_candidates(s: Any) -> None:
    rid = setup_run(s)
    src = Fake({"swing_ft": [sig("ABC"), sig("XYZ")]})
    out = service.scan(s, src, "fundtech-trader", "swing", rid)
    assert [c["symbol"] for c in out["candidates"]] == ["ABC", "XYZ"]
    v = lifecycle.versions(s, "swing_ft")
    # bootstrap templates start UNVALIDATED (paper), never approved
    assert [(x.version, x.status, x.agent) for x in v] == [(1, "paper", "fundtech-trader")]
    assert out["candidates"][0]["version_status"] == "paper"
    with pytest.raises(LookupError):
        service.scan(s, src, "risk-manager", "swing", rid)


def test_unvalidated_paper_candidates_never_reach_the_leader(s: Any) -> None:
    rid = setup_run(s)
    out = service.scan(s, Fake({"swing_ft": [sig("ABC")]}), "fundtech-trader", "swing", rid)
    assert out["candidates"][0]["version_status"] == "paper"
    ds = service.run_consensus(s, rid)
    assert [d.final for d in ds] == ["no_trade"]  # paper versions don't vote or publish


def test_full_pipeline_leader_and_agent_books(s: Any) -> None:
    rid = setup_run(s)
    lifecycle.ensure_versions(s, REG["swing_ft"])
    approve(s, "swing_ft")
    out = service.scan(
        s, Fake({"swing_ft": [sig("ABC"), sig("XYZ")]}), "fundtech-trader", "swing", rid
    )
    abc, xyz = (c["candidate_id"] for c in out["candidates"])
    store.save_report(
        s,
        AgentReport.model_validate(
            {
                "agent": "fundtech-trader",
                "run_id": rid,
                "as_of": NOW.isoformat(),
                "knowledge_used": [K],
                "candidates": [
                    {
                        "candidate_id": abc,
                        "keep": True,
                        "bias": "bull",
                        "strength": "0.9",
                        "evidence": ["quality score 62, breakout above 20-day high"],
                    },
                    {
                        "candidate_id": xyz,
                        "keep": False,
                        "bias": "neutral",
                        "strength": "0.2",
                        "drop_reason": "extended 3 ATR above EMA20",
                    },
                ],
            }
        ),
        NOW,
    )
    ds = service.run_consensus(s, rid)
    by = {d.symbol: d for d in ds}
    assert by["ABC"].final == "buy" and by["ABC"].candidate_id == abc
    assert by["XYZ"].final == "no_trade"
    res = service.submit(s, rid, CFG, R, NOW)
    assert res["errors"] == []
    assert [x["symbol"] for x in res["published"]] == ["ABC"]
    recs = s.scalars(select(db.Recommendation)).all()
    pub = [r for r in recs if r.published]
    assert len(pub) == 1
    for r in recs:
        assert r.agent == "fundtech-trader" and r.horizon == "swing"
        assert r.stop_loss and r.targets and r.quantity > 0  # stop, target, size on every record
    assert pub[0].decision_id == by["ABC"].id
    assert s.get(db.Decision, by["ABC"].id).rec_id == pub[0].id


def test_save_report_rejects_other_agents_candidate(s: Any) -> None:
    rid = setup_run(s)
    out = service.scan(s, Fake({"swing_ft": [sig("ABC")]}), "fundtech-trader", "swing", rid)
    cid = out["candidates"][0]["candidate_id"]
    with pytest.raises(LookupError):
        store.save_report(
            s,
            AgentReport.model_validate(
                {
                    "agent": "news-trader",
                    "run_id": rid,
                    "as_of": NOW.isoformat(),
                    "knowledge_used": [K],
                    "candidates": [
                        {"candidate_id": cid, "keep": True, "bias": "bull", "strength": "0.9"}
                    ],
                }
            ),
            NOW,
        )


def test_event_mode_blocks_everything(s: Any) -> None:
    rid = setup_run(s, mode="no_new_trades")
    service.scan(s, Fake({"swing_ft": [sig("ABC")]}), "fundtech-trader", "swing", rid)
    ds = service.run_consensus(s, rid)
    assert [d.rule for d in ds] == ["EVENT_MODE"]
    res = service.submit(s, rid, CFG, R, NOW)
    assert res["published"] == []


def test_stale_regime_fails_the_consensus_regime_rule(s: Any) -> None:
    # Milestone C, P-7: consensus uses the submit rule (store.select_regime), so a regime that
    # submit would refuse can never make a candidate look regime-compatible
    rid = setup_run(s, regime_at=NOW - timedelta(hours=97))
    service.scan(s, Fake({"swing_ft": [sig("ABC")]}), "fundtech-trader", "swing", rid)
    ds = service.run_consensus(s, rid)
    assert [d.rule for d in ds] == ["REGIME"]
    assert service.context(s, rid)["regime"] is None  # agents are not shown a stale regime


def test_paused_agent_gets_nothing(s: Any) -> None:
    rid = setup_run(s)
    service.set_status(s, "fundtech-trader", "paused", "kill switch", "user")
    out = service.scan(s, Fake({"swing_ft": [sig("ABC")]}), "fundtech-trader", "swing", rid)
    assert out.get("paused") and out["candidates"] == []
    service.set_status(s, "all", "active", "resume", "user")
    assert all(x["status"] == "active" for x in service.allocation(s, CFG))


def test_paper_version_only_fills_agent_book(s: Any) -> None:
    rid = setup_run(s)
    src = Fake({"longterm_ft": [sig("ABC")]})
    service.scan(s, src, "fundtech-trader", "long_term", rid)  # bootstrap v1 (paper)
    from retcom_market.strategies.templates import REGISTRY

    lifecycle.move(s, "longterm_ft", 1, "retired", actor="user", note="test")
    lifecycle.new_version(s, REGISTRY["longterm_ft"], {}, status="paper", note="test v2")
    rid2 = setup_run(s)
    out = service.scan(s, src, "fundtech-trader", "long_term", rid2)
    assert out["candidates"][0]["version_status"] == "paper"
    ds = service.run_consensus(s, rid2)
    assert ds[0].final == "no_trade"
    service.submit(s, rid2, CFG, R, NOW)
    recs = s.scalars(select(db.Recommendation).where(db.Recommendation.run_id == rid2)).all()
    assert all(not r.published for r in recs)


def test_drop_by_leader_is_logged(s: Any) -> None:
    rid = setup_run(s)
    lifecycle.ensure_versions(s, REG["swing_ft"])
    approve(s, "swing_ft")
    service.scan(s, Fake({"swing_ft": [sig("ABC")]}), "fundtech-trader", "swing", rid)
    d = service.run_consensus(s, rid)[0]
    res = service.submit(s, rid, CFG, R, NOW, {d.id: "results tomorrow"})
    assert res["dropped"] == [{"decision_id": d.id, "reason": "results tomorrow"}]
    assert s.get(db.Decision, d.id).status == "dropped"


def test_reweight_dry_run_and_apply(s: Any) -> None:
    dry = service.reweight(s, apply=False, by="dry-run")
    assert dry["applied"] is False
    assert sum(D(v) for v in dry["proposed"].values()) == pytest.approx(D(1), abs=D("0.001"))
    app = service.reweight(s, apply=True, by="user")
    assert app["applied"] and s.scalars(select(db.AgentWeights)).first().status == "active"


def test_propose_weights_bounds_and_shrinkage() -> None:
    from retcom_market.advisor import perf as pf

    eq = {a: D("0.2") for a in service.TRADERS}
    few = {a: pf.metrics([pf.Outcome(a, D(100), D(2))] * 3) for a in service.TRADERS}
    w = service.propose_weights(eq, few)
    assert all(D("0.05") <= v <= D("0.40") for v in w.values())
    star = dict(few)
    star["technical-trader"] = pf.metrics([pf.Outcome("t", D(100), D(1))] * 60)
    w2 = service.propose_weights(eq, star)
    assert w2["technical-trader"] > w2["news-trader"]
    assert w2["technical-trader"] - D("0.2") <= D("0.06")  # max step per week (after renorm)


def test_leaderboard_lists_every_trader(s: Any) -> None:
    lb = service.leaderboard(s, 30)
    assert [x["agent"] for x in lb["items"]] and len(lb["items"]) == 5
    assert all(x["enough_trades"] is False for x in lb["items"])


def test_lifecycle_rules(s: Any) -> None:
    from retcom_market.strategies.templates import REGISTRY

    lifecycle.ensure_versions(s, REGISTRY["swing_ft"])
    with pytest.raises(lifecycle.LifecycleError):
        lifecycle.move(s, "swing_ft", 1, "approved", actor="engine", note="x")  # user-only
    approve(s, "swing_ft", 1)  # v1 passes with full evidence
    v2 = lifecycle.new_version(s, REGISTRY["swing_ft"], {}, status="paper", note="v2")
    with pytest.raises(lifecycle.LifecycleError, match="Gate 6"):
        lifecycle.move(s, "swing_ft", v2.version, "approved", actor="user", note="x")
    v2.metrics = {"gate6_passed": True}  # Gate 6 alone is not enough any more
    with pytest.raises(lifecycle.LifecycleError, match="backtest gates"):
        lifecycle.move(s, "swing_ft", v2.version, "approved", actor="user", note="x")
    approve(s, "swing_ft", v2.version)
    st = {v.version: v.status for v in lifecycle.versions(s, "swing_ft")}
    assert st == {1: "retired", 2: "approved"}
    lifecycle.move(s, "swing_ft", 2, "suspended", actor="engine", note="drift")
    st = {v.version: v.status for v in lifecycle.versions(s, "swing_ft")}
    assert st == {1: "approved", 2: "suspended"}  # rolled back


def test_submit_with_backtest_evidence_from_evaluate_version(s: Any) -> None:
    """Versions carry metrics written by agents.backtest; submit must read that shape."""
    from retcom_market.agents.backtest import _brief

    rid = setup_run(s)
    lifecycle.ensure_versions(s, REG["swing_ft"])
    approve(s, "swing_ft")
    service.scan(s, Fake({"swing_ft": [sig("ABC")]}), "fundtech-trader", "swing", rid)
    v = lifecycle.versions(s, "swing_ft")[0]
    rep = {"trades": 60, "expectancy_r": 0.25, "profit_factor": 1.6, "max_dd": 0.04, "gates": {}}
    v.metrics = {**v.metrics, "out_of_sample": _brief(rep), "passed_backtest_gates": True}
    service.run_consensus(s, rid)
    res = service.submit(s, rid, CFG, R, NOW)
    assert res["errors"] == [] and len(res["published"]) == 1
    v.metrics = {
        "out_of_sample": _brief({**rep, "expectancy_r": -0.2}),
        "passed_backtest_gates": False,
    }
    rid2 = setup_run(s)
    service.scan(s, Fake({"swing_ft": [sig("XYZ")]}), "fundtech-trader", "swing", rid2)
    service.run_consensus(s, rid2)
    res2 = service.submit(s, rid2, CFG, R, NOW)
    assert res2["errors"] == [] and res2["published"] == []  # negative backtest: vetoed


def test_trade_eligibility_policy(s: Any) -> None:
    lifecycle.ensure_versions(s, REG["swing_ft"])
    e = lifecycle.trade_eligibility(s, "swing_ft", 1)
    assert (e.allowed, e.status, e.validation) == (True, "paper", "unvalidated")
    off = {"paper_unvalidated": {"allow_paper_trading": False}}
    e = lifecycle.trade_eligibility(s, "swing_ft", 1, off)
    assert not e.allowed and e.reason == "LIFECYCLE_UNVALIDATED_PAPER_DISABLED"
    assert not lifecycle.trade_eligibility(s, "swing_ft", 1, {}).allowed  # missing config: closed
    approve(s, "swing_ft")
    assert lifecycle.trade_eligibility(s, "swing_ft", 1).validation == "validated"
    lifecycle.move(s, "swing_ft", 1, "suspended", actor="engine", note="drift")
    e = lifecycle.trade_eligibility(s, "swing_ft", 1)
    assert not e.allowed and e.reason == "LIFECYCLE_NOT_TRADING:suspended"
    e = lifecycle.trade_eligibility(s, "legacy_setup", 1)  # no version row: unvalidated
    assert e.allowed and e.status == "unregistered" and e.validation == "unvalidated"


def test_unvalidated_ideas_are_labelled_and_suspended_ones_never_trade(s: Any) -> None:
    rid = setup_run(s)
    service.scan(s, Fake({"swing_ft": [sig("ABC")]}), "fundtech-trader", "swing", rid)
    service.run_consensus(s, rid)
    service.submit(s, rid, CFG, R, NOW)
    recs = s.scalars(select(db.Recommendation).where(db.Recommendation.run_id == rid)).all()
    assert recs and all(not r.published for r in recs)  # agent book only
    lc = recs[0].record["computed"]["lifecycle"]
    assert lc == {
        "strategy_version": 1,
        "status": "paper",
        "validation": "unvalidated",
        "note": "Only 'validated' results passed the promotion gates.",
    }
    lifecycle.move(s, "swing_ft", 1, "suspended", actor="engine", note="failed safety check")
    rid2 = setup_run(s)
    out = service.scan(s, Fake({"swing_ft": [sig("XYZ")]}), "fundtech-trader", "swing", rid2)
    assert out["candidates"] == []  # suspended versions produce no candidates at all
    vetoes = s.scalars(select(db.Veto).where(db.Veto.run_id == rid2)).all()
    assert vetoes == []

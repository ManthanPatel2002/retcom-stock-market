from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from retcom_market.advisor import db, report, store
from retcom_market.advisor.indicators import Bar
from retcom_market.advisor.models import AgentReport, RecommendationIn
from retcom_market.advisor.risk import load_risk_config
from retcom_market.advisor.rules import default_rules

D = Decimal
NOW = datetime(2026, 12, 7, 14, 0, tzinfo=UTC)
CFG = load_risk_config()
R = default_rules()


@pytest.fixture
def s(tmp_path):
    with store.session_scope(f"sqlite:///{tmp_path / 't.db'}") as sess:
        yield sess


def setup_run(s, styles=None):
    rid = store.new_run(s, "eod", NOW)
    allowed = styles or {"long_breakout": "full", "mean_reversion_long": "full"}
    reg = store.save_snapshot(
        s,
        kind="regime",
        source="t",
        as_of=NOW,
        run_id=rid,
        payload={"trend": "up", "vix": "13", "allowed_styles": allowed},
    )
    store.save_snapshot(
        s, kind="news_check", source="t", as_of=NOW, run_id=rid, payload={"event_mode": "normal"}
    )
    bars = store.save_snapshot(
        s, kind="universe_bars", source="t", as_of=NOW, run_id=rid, payload={"x": 1}
    )
    return rid, reg, bars


def rec(rid, sid, votes=None, **over):
    c = {
        "strategy_id": "swing_s2_breakout",
        "timeframe": "swing",
        "instrument": {"exchange": "NSE", "symbol": "ABC", "segment": "delivery", "sector": "it"},
        "side": "buy",
        "entry_type": "stop",
        "entry": "480",
        "stop_loss": "461.10",
        "targets": [{"price": "518", "pct_qty": 50}, {"price": "537", "pct_qty": 50}],
        "valid_until": (NOW + timedelta(days=3)).isoformat(),
        "atr": "12",
        "holding_days_max": 20,
        "snapshot_ids": [sid],
        "as_of": NOW.isoformat(),
        "impact_cost_pct": "0.01",
    }
    c.update(over)
    return RecommendationIn.model_validate(
        {
            "run_id": rid,
            "candidate": c,
            "reasons": {"technical": ["52-week-high breakout on 2x volume"]},
            "knowledge_used": [
                "knowledge/20-recommendation-playbooks/swing-positional-playbook.md#3"
            ],
            "invalidation": {"text": "Daily close back below 461", "rule": "CLOSE_BELOW(461)"},
            "votes": votes or [{"agent": "technical-analyst", "bias": "bull", "strength": "0.9"}],
            "regime": {"trend": "up"},
            "news_check": "no high-impact events in window",
        }
    )


def test_submit_accepts_and_computes_size_confidence(s):
    rid, _, sid = setup_run(s)
    out = store.submit(s, rec(rid, sid), CFG, R, NOW)
    assert out["accepted"] and out["quantity"] > 0
    assert out["confidence"]["band"] == "medium"  # no backtest evidence yet -> capped
    row = s.get(db.Recommendation, out["id"])
    assert row.status == "proposed" and row.phase == "paper"
    md = report.render(s, rid)
    assert "BUY ABC" in md and "Paper trading only" in md and "CLOSE_BELOW(461)" in md


def test_submit_rejects_unknown_snapshot_and_missing_news(s):
    rid, _, _ = setup_run(s)
    with pytest.raises(store.SubmitError, match="unknown snapshot"):
        store.submit(s, rec(rid, "nope"), CFG, R, NOW)
    rid2 = store.new_run(s, "eod", NOW)
    other_sid = setup_run(s)[2]
    with pytest.raises(store.SubmitError, match="no news check"):
        store.submit(s, rec(rid2, other_sid), CFG, R, NOW)


def _approved(s, sid="swing_s2_breakout", status="approved", metrics=None):
    s.add(
        db.StrategyVersion(
            strategy_id=sid, version=1, status=status, params={}, metrics=metrics or {}
        )
    )
    s.flush()


def leader(decision_id="dec-1"):
    """Owner of a consensus decision for the leader book (what agents.service.submit passes)."""
    return store.Owner("technical-trader", "swing", "equity", D(100000), True, decision_id)


def test_no_evidence_and_split_agents_is_low_confidence_not_published(s):
    rid, _, sid = setup_run(s)
    _approved(s)
    votes = [
        {"agent": "technical-analyst", "bias": "bull", "strength": "0.9"},
        {"agent": "money-flows", "bias": "bear", "strength": "0.6"},
    ]
    r = rec(rid, sid, votes=votes, impact_cost_pct="0.3")
    out = store.submit(s, r, CFG, R, NOW, leader(), source="agents.consensus")
    assert out["verdict"] == "not_published"


def test_backtest_evidence_lifts_confidence(s):
    rid, _, sid = setup_run(s)
    s.add(
        db.StrategyVersion(
            strategy_id="swing_s2_breakout",
            version=1,
            status="approved",
            params={},
            metrics={"out_of_sample": {"expectancy_r": "0.3", "n": 120}},
        )
    )
    s.flush()
    out = store.submit(s, rec(rid, sid), CFG, R, NOW)
    assert out["confidence"]["band"] == "high" and out["evidence"]["used"] == "backtest_oos"


def test_negative_backtest_with_enough_trades_is_vetoed(s):
    rid, _, sid = setup_run(s)
    s.add(
        db.StrategyVersion(
            strategy_id="swing_s2_breakout",
            version=1,
            status="approved",
            params={},
            metrics={"out_of_sample": {"expectancy_r": "-0.2", "n": 40}},
        )
    )
    s.flush()
    out = store.submit(s, rec(rid, sid), CFG, R, NOW)
    assert out["reasons"] == ["STRATEGY_NEGATIVE_BACKTEST"]


def test_regime_and_risk_vetoes_are_logged_not_published(s):
    rid, _, sid = setup_run(s, styles={"long_breakout": "no"})
    out = store.submit(s, rec(rid, sid), CFG, R, NOW)
    assert not out["accepted"] and out["reasons"] == ["REGIME_NOT_ALLOWED"]
    rid2, _, sid2 = setup_run(s)
    bad = store.submit(s, rec(rid2, sid2, targets=[{"price": "490", "pct_qty": 100}]), CFG, R, NOW)
    assert "REWARD_RISK_BELOW_MIN" in bad["reasons"]
    assert len(s.query(db.Veto).all()) == 2


def test_agent_report_requires_known_snapshots(s):
    rid, _, sid = setup_run(s)
    rep = AgentReport.model_validate(
        {
            "agent": "global-markets",
            "run_id": rid,
            "as_of": NOW,
            "knowledge_used": ["knowledge/README.md"],
            "views": [
                {
                    "instrument": "NIFTY",
                    "bias": "bull",
                    "strength": "0.5",
                    "horizon": "intraday",
                    "snapshot_ids": [sid],
                }
            ],
        }
    )
    assert store.save_report(s, rep, NOW) > 0
    bad = rep.model_copy(
        update={"views": (rep.views[0].model_copy(update={"snapshot_ids": ("x",)}),)}
    )
    with pytest.raises(LookupError):
        store.save_report(s, bad, NOW)


@pytest.mark.parametrize(
    "update,match",
    [
        ({"knowledge_used": ("k",)}, "must be a knowledge/ file"),
        ({"knowledge_used": ("knowledge/../pyproject.toml",)}, "must be a knowledge/ file"),
        ({"knowledge_used": ("knowledge/no-such-file.md",)}, "not found"),
        ({"as_of": NOW + timedelta(hours=5)}, "future"),
    ],
)
def test_agent_report_rejects_placeholders_and_future_time(s, update, match):
    rid, _, _ = setup_run(s)
    rep = AgentReport.model_validate(
        {
            "agent": "news-events",
            "run_id": rid,
            "as_of": NOW,
            "knowledge_used": ["knowledge/README.md"],
        }
    )
    with pytest.raises(LookupError, match=match):
        store.save_report(s, rep.model_copy(update=update), NOW)


def test_paper_update_closes_trade_and_state_reflects_pnl(s):
    rid, _, sid = setup_run(s)
    out = store.submit(s, rec(rid, sid), CFG, R, NOW)
    t = NOW + timedelta(hours=20)
    bars = [
        Bar(t, D(479), D(482), D(478), D(481), 1000),
        Bar(t + timedelta(days=1), D(481), D(540), D(480), D(538), 1000),
    ]
    changes = store.update_paper(s, lambda r: bars, R, NOW + timedelta(days=2))
    assert changes[0]["to"] == "closed"
    pt = s.get(db.PaperTrade, out["id"])
    assert pt.net_pnl is not None and pt.net_pnl > 0 and pt.r_multiple > 0
    st = store.portfolio_state(s, CFG, NOW + timedelta(days=2))
    assert st.equity_inr == CFG.capital_inr + pt.net_pnl and st.open_positions == ()
    events = [
        e.event for e in s.query(db.RecEvent).filter_by(rec_id=out["id"]).order_by(db.RecEvent.id)
    ]
    assert events == ["proposed", "entry", "target", "target"]
    store.update_paper(s, lambda r: bars, R, NOW + timedelta(days=3))  # idempotent: closed stays
    assert len(s.query(db.RecEvent).filter_by(rec_id=out["id"]).all()) == 4


def test_decimal_roundtrip_exact_on_sqlite(s):
    rid, _, _ = setup_run(s)
    s.add(
        db.AgentViewRow(
            run_id=rid,
            agent="x-y",
            instrument="I",
            bias="bull",
            strength=D("0.123456789012345678"),
            horizon="swing",
        )
    )
    s.flush()
    v = s.query(db.AgentViewRow).one()
    assert v.strength == D("0.123456789012345678")


@pytest.mark.parametrize("status", ["candidate", "backtested", "suspended", "retired"])
def test_non_trading_versions_are_vetoed_even_on_paper(s, status):
    rid, _, sid = setup_run(s)
    s.add(
        db.StrategyVersion(
            strategy_id="swing_s2_breakout", version=1, status=status, params={}, metrics={}
        )
    )
    s.flush()
    out = store.submit(s, rec(rid, sid), CFG, R, NOW)
    assert out == {
        "accepted": False,
        "verdict": "vetoed",
        "reasons": [f"LIFECYCLE_NOT_TRADING:{status}"],
    }
    assert s.query(db.Recommendation).count() == 0
    assert s.query(db.Veto).one().reasons == [f"LIFECYCLE_NOT_TRADING:{status}"]


def test_legacy_setup_without_version_is_recorded_as_unvalidated(s):
    rid, _, sid = setup_run(s)
    out = store.submit(s, rec(rid, sid), CFG, R, NOW)
    lc = s.get(db.Recommendation, out["id"]).record["computed"]["lifecycle"]
    assert lc["status"] == "unregistered" and lc["validation"] == "unvalidated"


def _open_trade(s, close):
    rid, _, sid = setup_run(s)
    out = store.submit(s, rec(rid, sid), CFG, R, NOW)
    t = NOW + timedelta(hours=20)
    bars = [
        Bar(t, D(479), max(D(482), D(close)), min(D(478), D(close)), D(close), 1000)
    ]  # stop entry 480 fills, stays open
    store.update_paper(s, lambda r: bars, R, t)
    return s.get(db.PaperTrade, out["id"]), s.get(db.Recommendation, out["id"]), t, rid, sid


def test_daily_loss_counts_open_mtm_loss_with_charges(s):
    pt, _, t, _, _ = _open_trade(s, "470")
    assert pt.qty_open > 0 and pt.mark_pnl < 0 and pt.mark_at == t
    st = store.portfolio_state(s, CFG, t)
    assert st.day_pnl_inr == 0 and st.open_mtm_loss_inr == pt.mark_pnl
    assert st.day_loss_basis_inr == pt.mark_pnl


def test_open_gains_never_offset_the_daily_loss(s):
    pt, _, t, _, _ = _open_trade(s, "494")
    assert pt.mark_pnl > 0
    assert store.portfolio_state(s, CFG, t).open_mtm_loss_inr == 0


def test_stale_mark_counts_as_stopped_out(s):
    _, r, t, _, _ = _open_trade(s, "494")
    late = t + timedelta(hours=CFG.mark_max_age_hours + 1)
    st = store.portfolio_state(s, CFG, late)
    assert st.open_mtm_loss_inr == -(r.risk_inr + r.costs_est_inr)


def test_open_loss_alone_triggers_the_daily_loss_stop(s):
    pt, _, t, rid, sid = _open_trade(s, "470")
    tight = CFG.model_copy(update={"daily_loss_stop_pct": D("0.1")})  # cap = 500 INR
    assert -pt.mark_pnl > tight.capital_inr * D("0.001")
    out = store.submit(
        s,
        rec(
            rid,
            sid,
            instrument={
                **rec(rid, sid).candidate.instrument.model_dump(mode="json"),
                "symbol": "XYZ",
            },
        ),
        tight,
        R,
        t,
    )
    assert out["verdict"] == "vetoed" and "DAILY_LOSS_STOP" in out["reasons"]


# ── one pipeline: publication policy, provenance, idempotency, freshness (Milestone B) ─────────
def test_direct_submissions_never_reach_the_leader_book(s):
    rid, _, sid = setup_run(s)
    _approved(s)  # even a validated version
    for sym, src in (("ABC", "strategies.scan"), ("XYZ", "advisor.cli")):
        inst = {"exchange": "NSE", "symbol": sym, "segment": "delivery", "sector": "it"}
        out = store.submit(s, rec(rid, sid, instrument=inst), CFG, R, NOW, source=src)
        row = s.get(db.Recommendation, out["id"])
        assert out["accepted"] and out["book"] == "agent" and row.published is False
        assert row.record["computed"]["provenance"]["pipeline"] == "direct"
        assert row.record["computed"]["provenance"]["source"] == src
        assert row.record["computed"]["provenance"]["agent_lineage"] is None  # no model involved


def test_leader_book_needs_a_decision_and_a_validated_version(s):
    rid, _, sid = setup_run(s)
    with pytest.raises(store.SubmitError, match="consensus decision"):
        store.submit(s, rec(rid, sid), CFG, R, NOW, leader(decision_id=None))
    _approved(s, status="paper")  # unvalidated: consensus must not publish it
    out = store.submit(s, rec(rid, sid), CFG, R, NOW, leader(), source="agents.consensus")
    assert out["reasons"] == ["LIFECYCLE_NOT_VALIDATED_FOR_LEADER_BOOK"]
    assert s.query(db.Recommendation).count() == 0


def test_published_record_carries_provenance(s):
    rid, _, sid = setup_run(s)
    _approved(s)
    out = store.submit(s, rec(rid, sid), CFG, R, NOW, leader(), source="agents.consensus")
    row = s.get(db.Recommendation, out["id"])
    assert row.published is True and row.record["schema_version"] == "rec.v1"
    p = row.record["computed"]["provenance"]
    assert p["pipeline"] == "leader" and p["source"] == "agents.consensus"
    assert p["correlation_id"] == rid and p["decision_id"] == "dec-1"
    assert p["instrument_id"] == "NSE:delivery:ABC"
    assert p["data_as_of"] == NOW.isoformat() and p["data_age_s"] == 0
    assert p["sim_version"] and p["rules_version"].startswith("sha256:")
    # lineage (Milestone C): hashes of the config and of every snapshot the decision used
    assert p["config_hashes"]["risk_config"].startswith("sha256:")
    assert p["config_hashes"]["fundamentals_profiles"]["factor_v1"].startswith("sha256:")
    snap = row.record["computed"]["regime_snapshot"]
    assert set(p["snapshot_checksums"]) == {sid, snap, row.record["computed"]["news_snapshot"]}
    assert p["snapshot_checksums"][snap] == s.get(db.Snapshot, snap).checksum
    assert row.record["computed"]["lifecycle"]["validation"] == "validated"
    # AI lineage (Milestone D): agent + leader prompt files hashed, model only as declared
    lin = p["agent_lineage"]
    assert lin["lineage_version"] == "agent-lineage.v1" and lin["model_observed"] is None
    assert lin["reproducibility"] == "non_reproducible_provider_inference"
    assert [a["id"] for a in lin["agents"]] == ["technical-trader", "financial-advisor"]
    assert all(a["definition_sha256"].startswith("sha256:") for a in lin["agents"])
    assert lin["prompt_set_sha256"].startswith("sha256:") and lin["definitions_missing"] == []


def test_retried_submission_is_idempotent(s):
    rid, _, sid = setup_run(s)
    first = store.submit(s, rec(rid, sid), CFG, R, NOW, source="advisor.cli")
    again = store.submit(s, rec(rid, sid), CFG, R, NOW, source="advisor.cli")
    assert again["duplicate"] is True and again["id"] == first["id"]
    assert s.query(db.Recommendation).count() == 1
    until = (NOW + timedelta(days=2)).isoformat()
    other = store.submit(s, rec(rid, sid, valid_until=until), CFG, R, NOW, source="advisor.cli")
    # different terms = a new idea: it goes through risk again (one open idea per symbol)
    assert other["reasons"] == ["ALREADY_OPEN_IN_SYMBOL"]


def test_stale_future_and_unknown_source_are_refused(s):
    rid, _, sid = setup_run(s)
    old = (NOW - timedelta(hours=3)).isoformat()
    with pytest.raises(store.SubmitError, match="older than 2 h for intraday"):
        store.submit(s, rec(rid, sid, timeframe="intraday", as_of=old), CFG, R, NOW)
    with pytest.raises(store.SubmitError, match="in the future"):
        store.submit(s, rec(rid, sid, as_of=(NOW + timedelta(hours=1)).isoformat()), CFG, R, NOW)
    with pytest.raises(store.SubmitError, match="unknown source"):
        store.submit(s, rec(rid, sid), CFG, R, NOW, source="web")
    assert s.query(db.Recommendation).count() == 0
    swing_ok = (NOW - timedelta(days=3)).isoformat()  # daily-bar styles: 96 h
    assert store.submit(s, rec(rid, sid, as_of=swing_ok), CFG, R, NOW)["accepted"]


def test_instrument_id_is_stable_for_derivatives():
    from retcom_market.advisor.models import Instrument, instrument_id

    opt = Instrument.model_validate(
        {
            "exchange": "NSE",
            "symbol": "NIFTY",
            "segment": "options",
            "expiry": "2026-12-17",
            "strike": "25700.00",
            "option_type": "CE",
            "lot_size": 65,
        }
    )
    assert instrument_id(opt) == "NSE:options:NIFTY:2026-12-17:25700CE"

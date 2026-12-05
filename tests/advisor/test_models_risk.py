from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from retcom_market.advisor import confidence as conf
from retcom_market.advisor.models import AgentReport, AgentVote, Bias, Side
from retcom_market.advisor.risk import OpenRisk, PortfolioState, evaluate, load_risk_config
from retcom_market.advisor.rules import default_rules

from .conftest import NOW, TODAY, cand

D = Decimal
CFG = load_risk_config()
R = default_rules()


def st(**over):
    base = {"equity_inr": D(1000000), "peak_equity_inr": D(1000000)}
    base.update(over)
    return PortfolioState(**base)


def test_knowledge_sizing_example_1pct():
    cfg = CFG.model_copy(update={"risk_per_trade_pct": D(1), "max_position_pct": D(30)})
    d = evaluate(cand(), st(), cfg, R, today=TODAY)
    # Knowledge example: 10,000 / 18.90 = 529 shares before costs. Costs (~0.75/share round trip
    # at the stop) come out of the same budget, so quantity is a little lower; risk <= budget.
    assert 480 <= d.quantity < 529  # 496: delivery round trip ~0.25% (STT 0.1% each side)
    assert d.verdict == "approved"
    assert d.risk_inr <= D(10000)


def test_max_position_cap_binds_on_knowledge_example():
    cfg = CFG.model_copy(update={"risk_per_trade_pct": D(1)})
    d = evaluate(cand(), st(), cfg, R, today=TODAY)
    assert d.quantity == 312 and d.verdict == "reduced"  # 15% of 10 lakh / 480


def test_default_half_pct_and_rr():
    d = evaluate(cand(), st(), CFG, R, today=TODAY)
    assert 230 <= d.quantity < 264 and d.risk_inr <= D(5000)
    assert d.reward_risk == (D(38) * D("0.5") + D(57) * D("0.5")) / D("18.90")


@pytest.mark.parametrize(
    "over,code",
    [
        ({"stop_loss": "479"}, "STOP_DISTANCE_OUT_OF_ATR_BAND"),
        ({"targets": [{"price": "490", "pct_qty": 100}]}, "REWARD_RISK_BELOW_MIN"),
        ({"impact_cost_pct": "0.9"}, "ILLIQUID_IMPACT_COST"),
    ],
)
def test_candidate_vetoes(over, code):
    d = evaluate(cand(**over), st(), CFG, R, today=TODAY)
    assert d.verdict == "vetoed" and code in d.reasons


@pytest.mark.parametrize(
    "state,code",
    [
        ({"day_pnl_inr": D(-20000)}, "DAILY_LOSS_STOP"),
        ({"consecutive_losses": 5}, "CONSECUTIVE_LOSS_COOLOFF"),
        ({"event_mode": "no_new_trades"}, "EVENT_NO_NEW_TRADES"),
        ({"equity_inr": D(790000)}, "DD_PAUSE_REVIEW"),
        ({"paused_strategies": frozenset({"swing_breakout"})}, "STRATEGY_PAUSED"),
        (
            {"open_positions": (OpenRisk("XYZ", "it", D(28000), "swing"),)},
            "SECTOR_RISK",
        ),
        (
            {"open_positions": (OpenRisk("ABC", "bank", D(100), "swing"),)},
            "ALREADY_OPEN_IN_SYMBOL",
        ),
        (
            {
                "open_positions": tuple(
                    OpenRisk(f"S{i}", f"s{i}", D(9800), "swing") for i in range(5)
                )
            },
            "MAX_OPEN_RISK",
        ),
    ],
)
def test_portfolio_vetoes(state, code):
    d = evaluate(cand(), st(**state), CFG, R, today=TODAY)
    assert d.verdict == "vetoed" and code in d.reasons


def test_intraday_daily_stop_is_tighter():
    s = st(day_pnl_inr=D(-16000))
    assert "DAILY_LOSS_STOP" not in evaluate(cand(), s, CFG, R, today=TODAY).reasons
    d = evaluate(cand(timeframe="intraday"), s, CFG, R, today=TODAY)
    assert "DAILY_LOSS_STOP" in d.reasons


def test_reductions_multiply():
    d = evaluate(cand(), st(equity_inr=D(880000), india_vix=D(26)), CFG, R, today=TODAY)
    assert d.verdict == "reduced"
    assert d.size_multiplier == D("0.25")
    assert {"DD_HALF_SIZE", "VIX_HALF_SIZE"} <= set(d.reasons)


def test_position_cap_and_too_small():
    big = cand(entry="100", stop_loss="99", atr="1", targets=[{"price": "103", "pct_qty": 100}])
    d = evaluate(big, st(), CFG, R, today=TODAY)
    assert d.quantity == 1500 and "CAPPED_BY_MAX_POSITION" in d.reasons  # 15% of 10 lakh / 100
    tiny = evaluate(cand(), st(equity_inr=D(1000), peak_equity_inr=D(1000)), CFG, R, today=TODAY)
    assert "SIZE_BELOW_ONE_UNIT" in tiny.reasons


def test_options_defined_risk_lot_sizing():
    c = cand(
        timeframe="weekly_expiry",
        instrument={
            "exchange": "NSE",
            "symbol": "NIFTY",
            "segment": "options",
            "expiry": date(2026, 12, 8),
            "strike": "25000",
            "option_type": "CE",
            "lot_size": 65,
            "sector": "index",
        },
        entry="100",
        stop_loss="60",
        atr="30",
        max_loss_per_unit="100",
        targets=[{"price": "180", "pct_qty": 100}],
    )
    d = evaluate(c, st(), CFG, R, today=TODAY)
    assert d.lots == 1 and d.quantity == 65  # 5000 / (40*65=2600) -> 1 lot


def test_model_rejects_bad_levels_and_undefined_options():
    with pytest.raises(ValidationError):
        cand(stop_loss="490")
    with pytest.raises(ValidationError):
        cand(targets=[{"price": "470", "pct_qty": 100}])
    with pytest.raises(ValidationError):
        cand(targets=[{"price": "500", "pct_qty": 60}])
    with pytest.raises(ValidationError):
        cand(extra_field=1)
    with pytest.raises(ValidationError):
        cand(
            instrument={
                "exchange": "NSE",
                "symbol": "NIFTY",
                "segment": "options",
                "expiry": date(2026, 12, 8),
                "strike": "25000",
                "option_type": "CE",
            }
        )


def test_short_side_levels():
    c = cand(side="sell", entry="480", stop_loss="498", targets=[{"price": "440", "pct_qty": 100}])
    assert c.reward_risk == D(40) / D(18)


def test_agent_report_requires_snapshots_for_directional_views():
    base = {"agent": "global-markets", "run_id": "run-0001", "as_of": NOW, "knowledge_used": ["k"]}
    v = {"instrument": "NIFTY", "bias": "bull", "strength": "0.6", "horizon": "intraday"}
    with pytest.raises(ValidationError):
        AgentReport.model_validate({**base, "views": [v]})
    ok = AgentReport.model_validate({**base, "views": [{**v, "snapshot_ids": ["s1"]}]})
    assert ok.views[0].bias is Bias.BULL


def test_confidence_bands_and_no_evidence_cap():
    votes = [AgentVote(agent="technical-analyst", bias=Bias.BULL, strength=D(1))]
    c = conf.score(
        expectancy_r=None,
        n_trades=0,
        regime_fit=D(1),
        votes=votes,
        side=Side.BUY,
        weights={},
        impact_cost_pct=D("0.01"),
    )
    assert c.score == D("60.0") and c.band == "medium"  # no backtest evidence -> max 60
    c2 = conf.score(
        expectancy_r=D("0.3"),
        n_trades=100,
        regime_fit=D(1),
        votes=votes,
        side=Side.BUY,
        weights={},
        impact_cost_pct=D("0.01"),
    )
    assert c2.score == D("100.0") and c2.band == "high"
    with pytest.raises(ValueError):
        conf.score(
            expectancy_r=None,
            n_trades=0,
            regime_fit=D("0.7"),
            votes=votes,
            side=Side.BUY,
            weights={},
            impact_cost_pct=D(0),
        )


def test_confluence_weights_and_opposition():
    votes = [
        AgentVote(agent="a-one", bias=Bias.BULL, strength=D(1)),
        AgentVote(agent="b-two", bias=Bias.BEAR, strength=D(1)),
    ]
    assert conf.confluence(votes, Side.BUY, {"a-one": D("0.3"), "b-two": D("0.1")}) == D("0.75")
    assert conf.confluence(votes, Side.SELL, {}) == D("0.5")
    assert conf.confluence([], Side.BUY, {}) == 0

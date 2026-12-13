from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal as D
from typing import Any

import pytest

from retcom_market.advisor.models import AgentView, Bias, Timeframe
from retcom_market.specialists.contract import Fact, SpecialistResult
from retcom_market.validation import contradictions
from retcom_market.validation.engine import validate
from retcom_market.validation.models import (
    EligibilityIn,
    EventIn,
    LastBar,
    Preferences,
    QuoteIn,
    SizeIn,
    TradePlan,
    ValidationInput,
)

NOW = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)
FULL = {"allowed_styles": {"long_breakout": "full", "short": "no", "option_buy": "caution"}}


def res(
    agent: str,
    bias: Bias | None,
    status: str = "ok",
    ts: datetime = NOW,
    refs: tuple[str, ...] = ("snap:1",),
) -> SpecialistResult:
    view = None
    if bias is not None:
        view = AgentView(
            instrument="TESTCO",
            bias=bias,
            strength=D("0.6"),
            horizon=Timeframe.SWING,
            snapshot_ids=("snap:1",),
        )
    return SpecialistResult(
        agent=agent,  # type: ignore[arg-type]
        status=status,  # type: ignore[arg-type]
        instrument="TESTCO",
        started_at=NOW,
        finished_at=NOW,
        facts=(
            Fact(key="close", label="Close", value=D(100), unit="INR", source="snap:1", as_of=ts),
        ),
        view=view,
        evidence_refs=refs,
        missing_data=("x",) if status in ("partial", "insufficient_data") else (),
    )


def plan(**kw: Any) -> TradePlan:
    base: dict[str, Any] = dict(
        symbol="TESTCO",
        horizon="swing",
        side="long",
        entry=D(100),
        stop=D(95),
        targets=(D(110), D(120)),
        style="long_breakout",
        strategy_id="tech_swing",
        strategy_version=3,
        invalidation="daily close below 95",
        snapshot_ids=("snap:1",),
    )
    base.update(kw)
    return TradePlan(**base)


def good(**kw: Any) -> ValidationInput:
    base: dict[str, Any] = dict(
        now=NOW,
        horizon="swing",
        plan=plan(),
        specialists=(res("technical-trader", Bias.BULL), res("news-trader", Bias.NEUTRAL)),
        quote=QuoteIn(
            price=D("100.5"), live=True, ts=NOW - timedelta(seconds=30), snapshot_id="quote:1"
        ),
        last_bar=LastBar(close=D(100), session=date(2026, 12, 10), snapshot_id="bars:1"),
        atr=D(3),
        adv_inr=D(2_000_000_000),
        regime=FULL,
        regime_as_of=NOW - timedelta(hours=2),
        eligibility=EligibilityIn(allowed=True, status="approved", validation="validated"),
        size=SizeIn(
            quantity=400, risk_inr=D(2400), budget_inr=D(2500), position_value_inr=D(40000)
        ),
        capital_inr=D(500000),
        news_feed_ok=True,
    )
    base.update(kw)
    return ValidationInput(**base)


def failed(r: Any) -> set[str]:
    return {c.id for c in r.checks if not c.passed}


def test_all_good_is_ok_with_trade_plan() -> None:
    r = validate(good())
    assert r.verdict == "ok", r.reasons
    assert r.show_trade_plan and r.show_levels and r.reward_risk == D("2.00")
    assert r.r_multiples == (D("2.00"), D("4.00"))


def test_weighted_reward_risk() -> None:
    r = validate(good(plan=plan(target_weights=(D(50), D(50)))))
    assert r.reward_risk == D("3.00")


def test_target_weights_must_sum_to_100() -> None:
    with pytest.raises(ValueError):
        plan(target_weights=(D(50), D(40)))


@pytest.mark.parametrize(
    ("kw", "check"),
    [
        ({"plan": plan(stop=D(101))}, "stop_side"),
        ({"plan": plan(targets=(D(99),))}, "target_side"),
        ({"plan": plan(targets=(D(105),))}, "min_reward_risk"),  # 1R < swing minimum 2
        ({"atr": D("0.5")}, "stop_atr_band"),  # 10×ATR stop
        ({"atr": D(20)}, "stop_atr_band"),  # 0.25×ATR stop
        ({"adv_inr": D(50_000_000)}, "adv_floor"),
        (
            {
                "size": SizeIn(
                    quantity=0, risk_inr=D(0), budget_inr=D(2500), position_value_inr=D(0)
                )
            },
            "quantity_positive",
        ),
        (
            {
                "size": SizeIn(
                    quantity=600, risk_inr=D(3100), budget_inr=D(2500), position_value_inr=D(60000)
                )
            },
            "risk_within_budget",
        ),
        (
            {
                "eligibility": EligibilityIn(
                    allowed=False, status="retired", validation="not_trading"
                )
            },
            "lifecycle_eligible",
        ),
        ({"plan": plan(entry=D(130), stop=D(124), targets=(D(150),))}, "entry_near_price"),
        ({"plan": plan(snapshot_ids=())}, "plan_has_sources"),
        (
            {"plan": plan(instrument_kind="option"), "preferences": Preferences(fno_allowed=False)},
            "pref_fno",
        ),
    ],
)
def test_hard_failures_reject_and_drop_cards(kw: dict[str, Any], check: str) -> None:
    r = validate(good(**kw))
    assert r.verdict == "rejected" and check in failed(r), (r.verdict, failed(r))
    assert not r.show_trade_plan and not r.show_levels


def test_future_timestamp_rejected() -> None:
    r = validate(
        good(specialists=(res("technical-trader", Bias.BULL, ts=NOW + timedelta(minutes=5)),))
    )
    assert r.verdict == "rejected" and "no_future_timestamps" in failed(r)


def test_directional_view_without_evidence_rejected() -> None:
    r = validate(good(specialists=(res("technical-trader", Bias.BULL, refs=()),)))
    assert "specialists_have_evidence" in failed(r) and r.verdict == "rejected"


def test_missing_or_stale_price_is_insufficient() -> None:
    r = validate(good(quote=None, last_bar=None))
    assert r.verdict == "insufficient_data" and not r.show_levels
    stale = QuoteIn(price=D(100), live=True, ts=NOW - timedelta(minutes=10), snapshot_id="q")
    r = validate(good(horizon="intraday", plan=plan(horizon="intraday"), quote=stale))
    assert "intraday_live_quote" in failed(r) and r.verdict == "insufficient_data"


def test_price_mismatch_is_insufficient() -> None:
    q = QuoteIn(price=D(150), live=True, ts=NOW, snapshot_id="q")
    r = validate(good(quote=q, plan=plan(entry=D(150), stop=D(145), targets=(D(160),))))
    assert "price_consistent" in failed(r) and r.verdict == "insufficient_data"


def test_last_close_only_is_conditional() -> None:
    r = validate(good(quote=None))
    assert r.verdict == "conditional" and "quote_live" in failed(r) and r.show_trade_plan


def test_ad_hoc_idea_is_at_best_conditional() -> None:
    r = validate(good(plan=plan(strategy_id=None, strategy_version=None), eligibility=None))
    assert r.verdict == "conditional" and "validated_strategy" in failed(r)


def test_unvalidated_paper_strategy_is_conditional() -> None:
    e = EligibilityIn(allowed=True, status="paper", validation="unvalidated")
    assert validate(good(eligibility=e)).verdict == "conditional"


def test_regime_rules() -> None:
    r = validate(
        good(
            plan=plan(style="short", side="short", entry=D(100), stop=D(105), targets=(D(90),)),
            specialists=(res("technical-trader", Bias.BEAR),),
        )
    )
    assert r.verdict == "no_suitable_setup" and "regime_allows" in failed(r)
    assert not r.show_trade_plan and r.show_levels
    r = validate(good(regime=None))
    assert r.verdict == "conditional" and "regime_fit" in failed(r)
    r = validate(good(regime_as_of=NOW - timedelta(hours=200)))
    assert "regime_fresh" in failed(r)


def test_contradictions_detected() -> None:
    rs = (res("technical-trader", Bias.BULL), res("fundamental-trader", Bias.BEAR))
    r = validate(good(specialists=rs))
    assert r.verdict == "conflicting_evidence" and r.contradictions
    pairs = {(c.a, c.b) for c in r.contradictions}
    assert ("technical-trader", "fundamental-trader") in pairs
    assert ("trade_plan", "fundamental-trader") in pairs
    assert not r.show_trade_plan and r.show_levels


def test_neutral_and_failed_views_never_contradict() -> None:
    rs = [
        res("technical-trader", Bias.BULL),
        res("news-trader", Bias.NEUTRAL),
        res("fundamental-trader", None, status="insufficient_data"),
    ]
    assert contradictions.find(rs, None) == []


def test_events_window_and_intraday_block() -> None:
    soon = EventIn(at=NOW + timedelta(minutes=30), impact="high", title="RBI policy")
    r = validate(good(events=(soon,)))
    assert r.verdict == "conditional" and "no_event_in_window" in failed(r)
    q = QuoteIn(price=D("100.5"), live=True, ts=NOW - timedelta(seconds=30), snapshot_id="q")
    r = validate(
        good(
            horizon="intraday",
            plan=plan(horizon="intraday", targets=(D(110),)),
            quote=q,
            events=(soon,),
        )
    )
    assert r.verdict == "rejected" and "no_event_imminent" in failed(r)
    later = EventIn(at=NOW + timedelta(days=40), impact="high", title="far")
    assert "no_event_in_window" not in failed(validate(good(events=(later,))))


def test_warnings_never_upgrade_a_worse_verdict() -> None:
    r = validate(good(quote=None, last_bar=None, news_feed_ok=False, regime=None))
    assert r.verdict == "insufficient_data"


def test_analysis_without_plan() -> None:
    r = validate(
        ValidationInput(
            now=NOW, horizon="swing", specialists=(res("technical-trader", Bias.NEUTRAL),)
        )
    )
    assert r.verdict == "no_suitable_setup" and not r.show_trade_plan
    r = validate(
        ValidationInput(
            now=NOW,
            horizon="swing",
            specialists=(res("technical-trader", None, status="insufficient_data"),),
        )
    )
    assert r.verdict == "insufficient_data"
    r = validate(
        ValidationInput(now=NOW, horizon="swing", specialists=(res("technical-trader", Bias.BULL),))
    )
    assert r.verdict == "ok" and not r.show_trade_plan
    # news is fine but the price analysis is not: still no levels, so insufficient (not conditional)
    r = validate(
        ValidationInput(
            now=NOW,
            horizon="swing",
            specialists=(
                res("technical-trader", None, status="insufficient_data"),
                res("news-trader", Bias.NEUTRAL),
            ),
            news_feed_ok=False,
        )
    )
    assert r.verdict == "insufficient_data" and "technical_usable" in failed(r)


def test_specialist_failure_and_feed_down_are_conditional() -> None:
    rs = (
        res("technical-trader", Bias.BULL),
        SpecialistResult(
            agent="news-trader",
            status="timeout",
            instrument="TESTCO",
            started_at=NOW,
            finished_at=NOW,
            error_code="timeout",
        ),
    )
    r = validate(good(specialists=rs, news_feed_ok=False))
    assert r.verdict == "conditional"
    assert {"specialist_news-trader", "news_feed_ok"} <= failed(r)


def test_suitability_preferences() -> None:
    r = validate(good(preferences=Preferences(horizons=("long_term",))))
    assert r.verdict == "conditional" and "pref_horizon" in failed(r)
    big = SizeIn(quantity=400, risk_inr=D(2400), budget_inr=D(2500), position_value_inr=D(100000))
    r = validate(good(size=big, preferences=Preferences(max_position_pct=D(10))))
    assert "max_position" in failed(r)
    r = validate(good(size=big, adv_inr=D(2_000_000)))
    assert "order_vs_adv" in failed(r)

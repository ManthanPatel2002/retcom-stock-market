from datetime import date
from decimal import Decimal as D

import pytest

from retcom_market.advisor.costs import Segment, round_trip
from retcom_market.advisor.rules import default_rules
from retcom_market.validation import calc

DAY = date(2026, 12, 11)
TICK = D("0.05")


def test_risk_reward_long_and_tick_rounding() -> None:
    rr = calc.risk_reward("long", D("100.02"), D("95"), [D("110"), D("115")], TICK)
    assert rr.entry == D("100.00") and rr.risk_per_unit == D("5.00")
    assert rr.r_multiples == [D("2.00"), D("3.00")] and rr.risk_pct == D("5.00") and not rr.errors


def test_risk_reward_short_mirrors() -> None:
    rr = calc.risk_reward("short", D("100"), D("104"), [D("92")], TICK)
    assert rr.r_multiples == [D("2.00")] and not rr.errors


@pytest.mark.parametrize(
    ("side", "stop", "target", "err"),
    [
        ("long", "101", "110", "stop_on_wrong_side"),
        ("long", "100", "110", "stop_on_wrong_side"),  # zero risk
        ("long", "95", "99", "target_on_wrong_side"),
        ("short", "95", "90", "stop_on_wrong_side"),
    ],
)
def test_risk_reward_errors(side: calc.Side, stop: str, target: str, err: str) -> None:
    assert err in calc.risk_reward(side, D("100"), D(stop), [D(target)], TICK).errors


def test_risk_reward_rejects_non_positive() -> None:
    with pytest.raises(ValueError):
        calc.risk_reward("long", D("0"), D("95"), [], TICK)


def _size(**kw: object) -> calc.Size:
    args: dict[str, object] = dict(
        capital=D("500000"),
        risk_pct=D("0.5"),
        max_position_pct=D("15"),
        side="long",
        entry=D("100"),
        stop=D("95"),
        lot_size=1,
        segment=Segment.DELIVERY,
        rules=default_rules(),
        day=DAY,
    )
    args.update(kw)
    return calc.position_size(**args)  # type: ignore[arg-type]


def test_position_size_budget_includes_costs() -> None:
    s = _size(max_position_pct=D("100"))
    assert s.budget_inr == D("2500.00")
    # 500 shares would risk exactly 2500 before costs, so costs push it below 500.
    assert 0 < s.quantity < 500 and s.risk_inr <= s.budget_inr and s.capped_by is None
    cost = round_trip(
        default_rules(),
        segment=Segment.DELIVERY,
        buy_value=D(100) * s.quantity,
        sell_value=D(95) * s.quantity,
        day=DAY,
    ).total
    assert s.risk_inr == (D(5) * s.quantity + cost).quantize(D("0.01"))


def test_position_size_capped_by_max_position() -> None:
    s = _size(stop=D("99.5"))  # tiny stop: risk allows 5000 shares, 15% cap allows 750
    assert s.quantity == 750 and s.capped_by == "max_position_pct"


def test_position_size_lots_and_zero_cases() -> None:
    s = _size(lot_size=75, segment=Segment.FUTURES, max_position_pct=D("100"))
    assert s.quantity % 75 == 0
    tiny = _size(capital=D("1000"), lot_size=75, segment=Segment.FUTURES)
    assert tiny.quantity == 0 and tiny.reason == "risk_budget_below_one_lot"
    wrong = _size(stop=D("105"))
    assert wrong.quantity == 0 and wrong.reason == "stop_on_wrong_side"
    with pytest.raises(ValueError):
        _size(risk_pct=D("6"))


def L(kind: str, strike: str, side: str, prem: str, lots: int = 1) -> calc.OptionLeg:
    return calc.OptionLeg(kind, D(strike), side, D(prem), lots)  # type: ignore[arg-type]


def test_payoff_long_call_unlimited_profit() -> None:
    p = calc.option_payoff([L("CE", "100", "buy", "5")], lot_size=50)
    assert p.max_profit is None and p.max_loss == D("250") and p.breakevens == [D("105.00")]
    assert p.net_premium == D("250")


def test_payoff_bull_call_spread_defined() -> None:
    p = calc.option_payoff([L("CE", "100", "buy", "6"), L("CE", "110", "sell", "2")], lot_size=50)
    assert p.max_loss == D("200") and p.max_profit == D("300") and p.breakevens == [D("104.00")]


def test_payoff_short_call_unlimited_loss_and_short_put() -> None:
    p = calc.option_payoff([L("CE", "100", "sell", "5")], lot_size=10)
    assert p.max_loss is None and p.max_profit == D("50")
    q = calc.option_payoff([L("PE", "100", "sell", "5")], lot_size=10)
    assert q.max_loss == D("950") and q.breakevens == [D("95.00")]  # loss capped at S = 0


def test_payoff_iron_condor_two_breakevens() -> None:
    legs = [
        L("PE", "90", "buy", "1"),
        L("PE", "95", "sell", "2"),
        L("CE", "105", "sell", "2"),
        L("CE", "110", "buy", "1"),
    ]
    p = calc.option_payoff(legs, lot_size=1)
    assert p.max_profit == D("2") and p.max_loss == D("3")
    assert p.breakevens == [D("93.00"), D("107.00")]


def test_payoff_rejects_bad_legs() -> None:
    with pytest.raises(ValueError):
        calc.option_payoff([], lot_size=1)
    with pytest.raises(ValueError):
        calc.option_payoff([L("CE", "100", "buy", "-1")], lot_size=1)

from __future__ import annotations

import math
from datetime import date
from decimal import Decimal

import pytest
from sim_helpers import DAY, instruments

from retcom_market.sim.margin import (
    MarginLeg,
    delivery_addon,
    intraday_equity_margin,
    portfolio_margin,
)
from retcom_market.sim.payoff import PayoffLeg, summarize
from retcom_market.sim.pricing import black76, bs_spot, greeks76, implied_vol
from retcom_market.sim.rules import SimRules
from retcom_market.sim.types import Product, Side

D = Decimal
INST = {i.token: i for i in instruments()}
NIFTY = {"NIFTY": D("25700")}


# ----------------------------------------------------------------- pricing
def test_put_call_parity() -> None:
    f, k, t, s, r = 25700.0, 25600.0, 30 / 365, 0.15, 0.065
    c = black76(f, k, t, s, r, True)
    p = black76(f, k, t, s, r, False)
    assert c - p == pytest.approx(math.exp(-r * t) * (f - k), rel=1e-9)


def test_iv_round_trip_and_bounds() -> None:
    price = black76(25700, 25800, 7 / 365, 0.13, 0.065, True)
    iv = implied_vol(price, 25700, 25800, 7 / 365, 0.065, True)
    assert iv == pytest.approx(0.13, abs=1e-5)
    assert implied_vol(0.0, 25700, 25800, 0.02, 0.065, True) is None
    assert implied_vol(99999.0, 25700, 25800, 0.02, 0.065, True) is None


def test_greeks_signs_and_expiry() -> None:
    g = greeks76(25700, 25700, 7 / 365, 0.15, 0.065, True)
    assert 0.4 < g.delta < 0.6 and g.gamma > 0 and g.theta < 0 and g.vega > 0
    gp = greeks76(25700, 25700, 7 / 365, 0.15, 0.065, False)
    assert -0.6 < gp.delta < -0.4
    expired = greeks76(25800, 25700, 0, 0.15, 0.065, True)
    assert expired.price == pytest.approx(100) and expired.delta == 1.0
    assert bs_spot(100, 100, 0, 0.2, 0.05, True) == 0
    with pytest.raises(ValueError):
        black76(0, 100, 1, 0.2, 0.05, True)


# ----------------------------------------------------------------- payoff
def test_bull_call_spread_payoff() -> None:
    legs = [
        PayoffLeg(INST["C25700"], Side.BUY, 65, D(167)),
        PayoffLeg(INST["C25800"], Side.SELL, 65, D(115)),
    ]
    s = summarize(legs, D(25700))
    assert s.net_premium == D("-3380.00")  # (115-167) x 65
    assert s.max_loss == D("-3380.00")
    assert s.max_profit == D("3120.00")  # (100 - 52) x 65
    assert s.breakevens == (D("25752.00"),)
    assert s.risk_reward == D("0.92")


def test_naked_short_call_unlimited_loss() -> None:
    s = summarize([PayoffLeg(INST["C25700"], Side.SELL, 65, D(167))], D(25700))
    assert s.max_loss is None and s.max_profit == D("10855.00")
    assert s.breakevens == (D("25867.00"),)


def test_long_put_breakeven() -> None:
    s = summarize([PayoffLeg(INST["P25600"], Side.BUY, 65, D(80))], D(25700))
    assert s.breakevens == (D("25520.00"),)
    assert s.max_loss == D("-5200.00")


def test_payoff_requires_legs() -> None:
    with pytest.raises(ValueError):
        summarize([], D(1))


# ----------------------------------------------------------------- margin
def test_long_options_need_no_margin(rules: SimRules) -> None:
    m = portfolio_margin([MarginLeg(INST["C25700"], 65, D(167), Product.NRML)], NIFTY, rules, DAY)
    assert m.total == 0


def test_futures_margin_near_span_plus_exposure(rules: SimRules) -> None:
    m = portfolio_margin([MarginLeg(INST["F1"], 65, D(25750), Product.NRML)], NIFTY, rules, DAY)
    notional = D(25750) * 65
    assert D("0.09") * notional < m.total < D("0.25") * notional  # 9% scan + 2% exposure (+extreme)


def test_hedged_short_beats_naked(rules: SimRules) -> None:
    naked = portfolio_margin(
        [MarginLeg(INST["C25700"], -65, D(167), Product.NRML)], NIFTY, rules, date(2026, 12, 1)
    )
    hedged = portfolio_margin(
        [
            MarginLeg(INST["C25700"], -65, D(167), Product.NRML),
            MarginLeg(INST["C25800"], 65, D(115), Product.NRML),
        ],
        NIFTY,
        rules,
        date(2026, 12, 1),
    )
    assert 0 < hedged.total < naked.total
    assert hedged.span <= D(100) * 65 + D(1)  # can't lose more than the strike width


def test_intraday_equity_margin(rules: SimRules) -> None:
    assert intraday_equity_margin(D(100000), None, rules) == D("20000.00")
    assert intraday_equity_margin(D(100000), D(10), rules) == D("20000.00")  # VaR floor wins
    assert intraday_equity_margin(D(100000), D(2), rules) == D("50000.00")


def test_cnc_not_in_margin_and_missing_underlying(rules: SimRules) -> None:
    m = portfolio_margin([MarginLeg(INST["2885"], 10, D(1500), Product.CNC)], {}, rules, DAY)
    assert m.total == 0
    with pytest.raises(KeyError):
        portfolio_margin([MarginLeg(INST["F1"], 65, D(1), Product.NRML)], {}, rules, DAY)


def test_stock_fno_delivery_margin_in_expiry_week(rules: SimRules) -> None:
    leg = MarginLeg(INST["RF"], 500, D(1500), Product.NRML)
    assert delivery_addon(leg, D(1500), rules, date(2026, 12, 20)) == 0
    four = delivery_addon(leg, D(1500), rules, date(2026, 12, 25))
    one = delivery_addon(leg, D(1500), rules, date(2026, 12, 28))
    assert four == D("75000.00") and one == D("375000.00")
    otm = MarginLeg(INST["RC1500"], 500, D(10), Product.NRML)
    assert delivery_addon(otm, D(1400), rules, date(2026, 12, 28)) == 0

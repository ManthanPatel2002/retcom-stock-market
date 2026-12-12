"""One execution model: the same trade must fill and cost the same in the backtest simulator
(``advisor.paper.simulate``, used by every backtest) and in the paper engine (``sim.Engine``, used
by live paper trading). Both read ``sim/defaults/paper_rules.toml``.
"""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from sim_helpers import DAY, at

from retcom_market.advisor.costs import Leg, Segment, trade_charges
from retcom_market.advisor.indicators import Bar as AdvBar
from retcom_market.advisor.paper import PaperInput, simulate
from retcom_market.advisor.rules import load_rules as load_advisor_rules
from retcom_market.sim import SIM_VERSION
from retcom_market.sim.engine import Engine, OrderRequest
from retcom_market.sim.rules import SimRules
from retcom_market.sim.types import Bar, OrderType, Product, Side

D = Decimal
TOK = "2885"  # RELIANCE-EQ, NSE, tick 0.05 (sim_helpers.instruments)


def _engine_trade(eng: Engine, bars: list[tuple[str, str, str, str]]) -> tuple[list, list]:
    """Entry SL-M buy 10 @ trigger 1000, exit limit sell @ 1050, on the given (O,H,L,C) bars."""
    eng.use_quote_staleness = False
    t = at(10, 0)
    eng.on_bar(Bar(TOK, t, D(990), D(995), D(985), D(990)), t + timedelta(seconds=30))
    entry = eng.place(
        OrderRequest("A", TOK, Side.BUY, 10, OrderType.SL_M, Product.CNC, trigger=D(1000)),
        t + timedelta(minutes=1),
    )
    o, h, lo, c = bars[0]
    t1 = t + timedelta(minutes=5)
    eng.on_bar(Bar(TOK, t1, D(o), D(h), D(lo), D(c)), t1 + timedelta(minutes=1))
    exit_ = eng.place(
        OrderRequest("A", TOK, Side.SELL, 10, OrderType.LIMIT, Product.CNC, price=D(1050)),
        t1 + timedelta(minutes=2),
    )
    o, h, lo, c = bars[1]
    t2 = t1 + timedelta(minutes=5)
    eng.on_bar(Bar(TOK, t2, D(o), D(h), D(lo), D(c)), t2 + timedelta(minutes=1))
    fills = [e.data for e in eng.drain_events() if e.kind == "fill"]
    return [entry, exit_], fills


def test_same_trade_same_fills_and_charges_in_backtest_and_paper(
    eng: Engine, rules: SimRules
) -> None:
    bars = [("1002", "1010", "1001", "1008"), ("1040", "1060", "1035", "1055")]
    orders, fills = _engine_trade(eng, bars)
    assert [o.status.value for o in orders] == ["FILLED", "FILLED"]

    # Backtest: same bars, same entry/target, same rules file.
    t1 = at(10, 5)
    adv_bars = [
        AdvBar(t1, D(bars[0][0]), D(bars[0][1]), D(bars[0][2]), D(bars[0][3]), 0),
        AdvBar(t1 + timedelta(minutes=5), *(D(x) for x in bars[1]), 0),
    ]
    p = PaperInput(
        side="buy",
        entry_type="stop",
        entry=D(1000),
        stop=D(900),
        targets=((D(1050), 100),),
        quantity=10,
        created_at=t1,
        valid_until=t1 + timedelta(days=1),
        timeframe="swing",
        segment=Segment.DELIVERY,
        holding_days_max=20,
        impact_cost_pct=D(0),
        invalidation_rule="",
    )
    r = simulate(p, adv_bars, load_advisor_rules(sim=rules))

    # Fill prices identical.
    assert r.entry_price == orders[0].avg_price == D(fills[0]["price"])
    assert r.events[-1][2] == orders[1].avg_price == D(fills[1]["price"])
    # Entry: gap above the trigger -> open 1002, + (equity half-spread 5 + slippage 2) bps,
    # rounded up to the 0.05 tick -> 1002.75. Target: limit traded through -> 1050 exactly.
    assert r.entry_price == D("1002.75")
    assert r.events[-1][2] == D(1050)

    # Charges identical, component by component (engine: per fill, incl. DP on the sell day).
    engine_total: dict[str, Decimal] = {}
    for f in fills:
        for k, v in f["charges"].items():
            engine_total[k] = engine_total.get(k, D(0)) + D(v)
    assert r.charges is not None
    for k, v in engine_total.items():
        assert D(r.charges[k]) == v, k
    assert D(r.charges["total"]) == sum(engine_total.values())
    # Provenance recorded with the result.
    assert r.sim_version == SIM_VERSION and r.rules_version == rules.version
    assert rules.version.startswith("sha256:") and len(rules.version) == 19


def test_trade_charges_match_engine_fill_charges_for_partial_exits(rules: SimRules) -> None:
    """Two exit orders = two brokerage charges (per executed order), like the engine."""
    one = trade_charges(
        rules,
        segment=Segment.INTRADAY,
        legs=(Leg("buy", D(50000), DAY), Leg("sell", D(51000), DAY)),
    )
    two = trade_charges(
        rules,
        segment=Segment.INTRADAY,
        legs=(Leg("buy", D(50000), DAY), Leg("sell", D(25500), DAY), Leg("sell", D(25500), DAY)),
    )
    assert one.brokerage == D(40)  # Rs 20 cap per order x 2 orders
    assert two.brokerage == D(60)  # Rs 20 x 3 orders
    # STT is on value, not per order; each order is rounded to paise as posted (like the engine).
    assert abs(one.stt - two.stt) <= D("0.01")

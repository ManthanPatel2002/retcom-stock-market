from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest
from sim_helpers import DAY, at, instruments, quote

from retcom_market.sim import fills as F
from retcom_market.sim.charges import (
    brokerage_for_order,
    charge_key,
    dp_charge,
    exercise_charges,
    fill_charges,
    q_inr,
)
from retcom_market.sim.rules import SimRules, us_dst
from retcom_market.sim.types import (
    Bar,
    Exchange,
    Level,
    Order,
    OrderType,
    Product,
    Quote,
    Side,
)

D = Decimal
INST = {i.token: i for i in instruments()}


def total(ch: dict[str, Decimal]) -> Decimal:
    return sum(ch.values(), D(0))


# ----------------------------------------------------------------- charges
def test_delivery_buy_charges_worked_example(rules: SimRules) -> None:
    ch = fill_charges(
        rules,
        INST["2885"],
        side=Side.BUY,
        qty=100,
        price=D("1000"),
        product=Product.CNC,
        day=DAY,
        broker="angelone",
    )
    assert ch["brokerage"] == D(20)  # min(20, max(5, 0.1% of 1,00,000 = 100))
    assert ch["stt"] == D("100.000")
    assert ch["stamp"] == D("15.00000")
    assert q_inr(ch["exchange"]) == D("3.07")
    assert ch["sebi"] == D("0.1")
    assert q_inr(total(ch)) == D("142.34")


def test_intraday_sell_has_stt_no_stamp(rules: SimRules) -> None:
    ch = fill_charges(
        rules,
        INST["2885"],
        side=Side.SELL,
        qty=10,
        price=D("1000"),
        product=Product.MIS,
        day=DAY,
        broker="angelone",
    )
    assert ch["stt"] == D("2.50000")
    assert ch["stamp"] == 0
    assert ch["brokerage"] == D(10)  # 0.1% of 10,000


def test_equity_brokerage_minimum_and_cap(rules: SimRules) -> None:
    eq = INST["2885"]
    assert brokerage_for_order(rules, eq, "angelone", D(1000), DAY) == D(5)
    assert brokerage_for_order(rules, eq, "angelone", D(10_00_000), DAY) == D(20)
    assert brokerage_for_order(rules, eq, "angelone", D(0), DAY) == 0


def test_partial_fills_charge_brokerage_once_per_order(rules: SimRules) -> None:
    eq = INST["2885"]
    a = fill_charges(
        rules,
        eq,
        side=Side.BUY,
        qty=5,
        price=D(1000),
        product=Product.MIS,
        day=DAY,
        broker="angelone",
    )
    b = fill_charges(
        rules,
        eq,
        side=Side.BUY,
        qty=20,
        price=D(1000),
        product=Product.MIS,
        day=DAY,
        broker="angelone",
        order_value_before=D(5000),
        brokerage_before=a["brokerage"],
    )
    assert a["brokerage"] == D(5)
    assert a["brokerage"] + b["brokerage"] == D(20)


def test_option_sell_stt_changes_on_2026_04_01(rules: SimRules) -> None:
    opt = INST["C25700"]
    before = fill_charges(
        rules,
        opt,
        side=Side.SELL,
        qty=65,
        price=D(100),
        product=Product.NRML,
        day=date(2026, 3, 31),
        broker="angelone",
    )
    after = fill_charges(
        rules,
        opt,
        side=Side.SELL,
        qty=65,
        price=D(100),
        product=Product.NRML,
        day=date(2026, 4, 1),
        broker="angelone",
    )
    assert before["stt"] == D("6.5")  # 0.1% of 6,500
    assert after["stt"] == D("9.75")  # 0.15%
    assert after["brokerage"] == D(20)


def test_currency_has_no_stt_and_commodity_ctt(rules: SimRules) -> None:
    cur = fill_charges(
        rules,
        INST["USDF"],
        side=Side.SELL,
        qty=1,
        price=D("85"),
        product=Product.NRML,
        day=DAY,
        broker="angelone",
    )
    assert cur["stt"] == 0
    gold = fill_charges(
        rules,
        INST["GOLDF"],
        side=Side.SELL,
        qty=1,
        price=D("130000"),
        product=Product.NRML,
        day=DAY,
        broker="angelone",
    )
    assert gold["stt"] == D("1300.0000")  # CTT 0.01% of 1,30,00,000 (x100 multiplier)


def test_charge_key_mapping() -> None:
    assert charge_key(INST["2885"], Product.CNC) == "eq_delivery"
    assert charge_key(INST["2885"], Product.MIS) == "eq_intraday"
    assert charge_key(INST["F1"], Product.MIS) == "fut"
    assert charge_key(INST["GOLDC"], Product.NRML) == "com_opt"
    assert charge_key(INST["USDF"], Product.NRML) == "cur_fut"


def test_exercise_and_dp_charges(rules: SimRules) -> None:
    ch = exercise_charges(
        rules, INST["C25700"], qty=65, intrinsic=D(100), day=DAY, broker="angelone"
    )
    assert ch["stt"] == D("9.75")  # 0.15% of intrinsic 6,500
    assert (
        exercise_charges(rules, INST["C25700"], qty=65, intrinsic=D(0), day=DAY, broker="angelone")
        == {}
    )
    dp = dp_charge(rules, "angelone", DAY)
    assert dp["dp"] == D(20) and dp["gst"] == D("3.60")


def test_fill_charges_rejects_bad_input(rules: SimRules) -> None:
    with pytest.raises(ValueError):
        fill_charges(
            rules,
            INST["2885"],
            side=Side.BUY,
            qty=0,
            price=D(1),
            product=Product.CNC,
            day=DAY,
            broker="angelone",
        )


# ----------------------------------------------------------------- sessions
def test_sessions_and_mcx_dst(rules: SimRules) -> None:
    s = rules.session(Exchange.NSE, DAY)
    assert s is not None and s.open == at(9, 15) and s.mis_squareoff == at(15, 15)
    assert rules.session(Exchange.NSE, date(2026, 12, 12)) is None  # Saturday
    winter = rules.session(Exchange.MCX, DAY)  # December: US DST off -> 23:55
    summer = rules.session(Exchange.MCX, date(2026, 7, 8))
    assert winter is not None and winter.close == at(23, 55)
    assert summer is not None and summer.close == at(23, 30, day=date(2026, 7, 8))
    assert us_dst(date(2026, 3, 8)) and not us_dst(date(2026, 3, 7))
    assert not us_dst(date(2026, 11, 1))
    assert rules.next_trading_day(Exchange.NSE, date(2026, 12, 11)) == date(2026, 12, 14)


def test_rules_lookup_is_point_in_time(rules: SimRules) -> None:
    with pytest.raises(LookupError):
        rules.charge_row("fut", date(2019, 1, 1))


# ----------------------------------------------------------------- fills
def test_round_to_tick_adverse() -> None:
    assert F.round_to_tick(D("100.01"), D("0.05"), Side.BUY) == D("100.05")
    assert F.round_to_tick(D("100.04"), D("0.05"), Side.SELL) == D("100.00")
    assert F.round_to_tick(D("0.01"), D("0.05"), Side.SELL) == D("0.05")  # never below a tick


def test_market_walks_book_with_partials(rules: SimRules) -> None:
    q = Quote(
        "2885",
        at(10, 0),
        D(100),
        bids=(Level(D("99.95"), 10),),
        asks=(Level(D("100.05"), 30), Level(D("100.10"), 50)),
    )
    sl = F.market_slices(INST["2885"], q, Side.BUY, 60, rules)
    assert [s.qty for s in sl] == [30, 30]
    assert all(s.price >= D("100.05") for s in sl)  # slippage only makes it worse
    short = F.market_slices(INST["2885"], q, Side.SELL, 25, rules)
    assert sum(s.qty for s in short) == 10  # only visible depth fills


def test_limit_caps_book_walk(rules: SimRules) -> None:
    q = Quote("2885", at(10, 0), D(100), asks=(Level(D("100.05"), 30), Level(D("100.20"), 50)))
    sl = F.market_slices(INST["2885"], q, Side.BUY, 60, rules, limit=D("100.10"))
    assert [(s.price, s.qty) for s in sl] == [(D("100.05"), 30)]


def test_ltp_mode_uses_half_spread(rules: SimRules) -> None:
    q = Quote("2885", at(10, 0), D(1000))
    (s,) = F.market_slices(INST["2885"], q, Side.BUY, 5, rules)
    assert s.price == D("1000.70")  # 5 bps half spread + 2 bps slippage, tick-rounded up


def test_circuit_lock_blocks_fill(rules: SimRules) -> None:
    q = Quote("2885", at(10, 0), D(110), bids=(Level(D(110), 100),), upper_circuit=D(110))
    assert F.market_slices(INST["2885"], q, Side.BUY, 5, rules) == []


def test_stale_quote(rules: SimRules) -> None:
    q = quote("2885", "100", at(10, 0))
    assert F.is_stale(q, at(10, 0) + timedelta(seconds=6), rules)
    assert not F.is_stale(q, at(10, 0, 4), rules)


def _order(
    side: Side, ot: OrderType, price: str | None = None, trigger: str | None = None, qty: int = 10
) -> Order:
    return Order(
        "o",
        "A",
        "2885",
        side,
        qty,
        ot,
        Product.MIS,
        at(10, 0),
        price=D(price) if price else None,
        trigger=D(trigger) if trigger else None,
    )


def test_resting_limit_needs_trade_through(rules: SimRules) -> None:
    o = _order(Side.BUY, OrderType.LIMIT, "100")
    touching = Quote("2885", at(10, 1), D(100))
    through = Quote("2885", at(10, 1), D("99.95"))
    assert F.resting_limit_slices(INST["2885"], o, touching, rules) == []
    (s,) = F.resting_limit_slices(INST["2885"], o, through, rules)
    assert s.price == D(100)


def test_stop_trigger_direction() -> None:
    buy_stop = _order(Side.BUY, OrderType.SL_M, trigger="105")
    sell_stop = _order(Side.SELL, OrderType.SL_M, trigger="95")
    assert F.stop_triggered(buy_stop, D(105)) and not F.stop_triggered(buy_stop, D(104))
    assert F.stop_triggered(sell_stop, D(95)) and not F.stop_triggered(sell_stop, D(96))


def test_ttl_limit_tracks_ltp() -> None:
    o = _order(Side.BUY, OrderType.TTL)
    o.ttl_offset = D("0.10")
    assert F.ttl_limit(o, D("100.02"), D("0.05")) == D("100.10")


def _bar(o: str, h: str, low: str, c: str) -> Bar:
    return Bar("2885", at(10, 0), D(o), D(h), D(low), D(c))


def test_bar_fills(rules: SimRules) -> None:
    eq = INST["2885"]
    assert (
        F.bar_fill(
            eq, _order(Side.BUY, OrderType.LIMIT, "99"), _bar("100", "101", "99", "100"), rules
        )
        is None
    )
    fill = F.bar_fill(
        eq, _order(Side.BUY, OrderType.LIMIT, "99"), _bar("100", "101", "98.5", "99"), rules
    )
    assert fill is not None and fill.price == D(99)
    gap = F.bar_fill(
        eq, _order(Side.BUY, OrderType.LIMIT, "99"), _bar("98", "99", "97", "98"), rules
    )
    assert gap is not None and gap.price == D(98)  # marketable at the open
    stop_gap = F.bar_fill(
        eq, _order(Side.SELL, OrderType.SL_M, trigger="95"), _bar("90", "92", "89", "91"), rules
    )
    assert stop_gap is not None and stop_gap.price < D(90)  # gap through stop -> worse than open
    sl_limit = F.bar_fill(
        eq, _order(Side.SELL, OrderType.SL, "94", "95"), _bar("90", "92", "89", "91"), rules
    )
    assert sl_limit is None  # gapped past the stop-limit price: stays open
    mkt = F.bar_fill(eq, _order(Side.BUY, OrderType.MARKET), _bar("100", "101", "99", "100"), rules)
    assert mkt is not None and mkt.price > D(100)


def test_every_charge_component_is_in_paise(rules: SimRules) -> None:
    from retcom_market.sim.charges import fill_charges

    ch = fill_charges(
        rules,
        INST["2885"],
        side=Side.SELL,
        qty=7,
        price=D("1234.55"),
        product=Product.MIS,
        day=DAY,
        broker="angelone",
    )
    assert all(v == v.quantize(D("0.01")) for v in ch.values())
    assert all(v >= 0 for v in ch.values())

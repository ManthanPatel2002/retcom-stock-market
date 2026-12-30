from __future__ import annotations

from collections.abc import Callable
from datetime import date, timedelta
from decimal import Decimal

import pytest
from sim_helpers import DAY, at, instruments

from retcom_market.sim.account import Entry
from retcom_market.sim.engine import AccountLimits, Engine, Exits, OrderError, OrderRequest
from retcom_market.sim.rules import SimRules
from retcom_market.sim.settlement import (
    CAType,
    CorporateAction,
    apply_corporate_action,
    force_close_before_tender,
    settle_expiry,
)
from retcom_market.sim.types import Bar, Order, OrderStatus, OrderType, Product, Side, Validity

D = Decimal
Feed = Callable[..., None]


def req(tok: str = "2885", side: Side = Side.BUY, qty: int = 10, **kw: object) -> OrderRequest:
    return OrderRequest("A", tok, side, qty, **kw)  # type: ignore[arg-type]


def cash(eng: Engine) -> Decimal:
    return eng.accounts["A"].cash


# ----------------------------------------------------------------- validation
@pytest.mark.parametrize(
    ("r", "msg"),
    [
        (req(qty=0), "quantity"),
        (req("C25700", qty=10, product=Product.NRML), "lot size"),
        (req(order_type=OrderType.LIMIT), "limit price"),
        (req(order_type=OrderType.LIMIT, price=D("1000.03")), "tick"),
        (req(order_type=OrderType.SL_M), "trigger"),
        (req(product=Product.NRML), "derivatives only"),
        (req("C25700", qty=65, product=Product.CNC), "equity delivery"),
        (req("26000"), "not tradable"),
        (req("F1", qty=65 * 28), "freeze"),
        (req(order_type=OrderType.LIMIT, price=D("1500")), "too far"),
    ],
)
def test_rejections(eng: Engine, feed: Feed, r: OrderRequest, msg: str) -> None:
    feed("2885", "1000", at(10, 0), "999.95", "1000.05")
    feed("F1", "25750", at(10, 0), "25749", "25751")
    feed("C25700", "167", at(10, 0), "166.9", "167.1")
    o = eng.place(r, at(10, 0))
    assert o.status is OrderStatus.REJECTED and msg in o.reject_reason


def test_market_closed_and_amo(eng: Engine, feed: Feed) -> None:
    o = eng.place(req(), at(8, 0))
    assert o.status is OrderStatus.REJECTED and "closed" in o.reject_reason
    amo = eng.place(
        req(product=Product.CNC, amo=True, order_type=OrderType.LIMIT, price=D("1001")), at(8, 0)
    )
    assert amo.status is OrderStatus.AMO
    feed("2885", "1000", at(9, 15, 1), "999.95", "1000.05")
    eng.on_time(at(9, 15, 1))
    assert amo.status is OrderStatus.FILLED and amo.avg_price == D("1000.05")


def test_idempotency_key(eng: Engine, feed: Feed) -> None:
    feed("2885", "1000", at(10, 0), "999.95", "1000.05")
    a = eng.place(req(client_key="k1"), at(10, 0))
    b = eng.place(req(client_key="k1"), at(10, 0))
    assert a is b and len(eng.accounts["A"].positions) == 1


# ----------------------------------------------------------------- CNC
def test_cnc_buy_sell_cycle_cash_and_holdings(eng: Engine, feed: Feed) -> None:
    feed("2885", "1000", at(10, 0), "999.95", "1000.05")
    start = cash(eng)
    o = eng.place(req(qty=100, product=Product.CNC), at(10, 0))
    assert o.status is OrderStatus.FILLED
    h = eng.accounts["A"].holdings["2885"]
    assert h.qty == 100 and h.t1_qty == 100
    fill_value = o.avg_price * 100
    assert cash(eng) < start - fill_value  # value + charges
    sell = eng.place(req(side=Side.SELL, qty=150, product=Product.CNC), at(10, 1))
    assert sell.status is OrderStatus.REJECTED and "holdings" in sell.reject_reason
    feed("2885", "1000", at(10, 1), "999.95", "1000.05")
    eng.place(req(side=Side.SELL, qty=100, product=Product.CNC), at(10, 1))
    assert eng.accounts["A"].holdings["2885"].qty == 0
    dp = [e for e in eng.accounts["A"].ledger if e.kind is Entry.CHARGES and "dp=" in e.note]
    assert len(dp) == 1


def test_insufficient_funds(eng: Engine, feed: Feed) -> None:
    feed("2885", "1000", at(10, 0), "999.95", "1000.05")
    o = eng.place(req(qty=600, product=Product.CNC), at(10, 0))
    assert o.status is OrderStatus.REJECTED and "insufficient" in o.reject_reason
    mis = eng.place(req(qty=600, product=Product.MIS), at(10, 0))  # 20% margin -> fits
    assert mis.status is OrderStatus.FILLED


# ----------------------------------------------------------------- limits, stops, exits
def test_limit_rests_then_fills_on_trade_through(eng: Engine, feed: Feed) -> None:
    feed("2885", "1000", at(10, 0), "999.95", "1000.05")
    o = eng.place(req(order_type=OrderType.LIMIT, price=D("995")), at(10, 0))
    assert o.status is OrderStatus.OPEN
    feed("2885", "995", at(10, 1))
    assert o.status is OrderStatus.OPEN  # touch is not enough
    feed("2885", "994.9", at(10, 2))
    assert o.status is OrderStatus.FILLED and o.avg_price == D(995)


def test_ioc_cancels_remainder(eng: Engine) -> None:
    from retcom_market.sim.types import Level, Quote

    eng.on_quote(Quote("2885", at(10, 0), D(1000), asks=(Level(D("1000.05"), 4),)), at(10, 0))
    o = eng.place(req(qty=10, validity=Validity.IOC), at(10, 0))
    assert o.filled_qty == 4 and o.status is OrderStatus.CANCELLED


def test_attached_target_and_stop_oco(eng: Engine, feed: Feed) -> None:
    feed("2885", "1000", at(10, 0), "999.95", "1000.05")
    entry = eng.place(req(exits=Exits(target=D("1010"), stop=D("990"))), at(10, 0))
    assert entry.status is OrderStatus.FILLED
    kids = [o for o in eng.orders.values() if o.parent_id == entry.id]
    assert {o.tag for o in kids} == {"TARGET", "STOP"}
    feed("2885", "1010.5", at(10, 5), "1010.45", "1010.55")
    target = next(o for o in kids if o.tag == "TARGET")
    stop = next(o for o in kids if o.tag == "STOP")
    assert target.status is OrderStatus.FILLED and stop.status is OrderStatus.CANCELLED
    assert eng.position("A", "2885", Product.MIS).qty == 0  # type: ignore[union-attr]


def test_trailing_stop_moves_up_only(eng: Engine, feed: Feed) -> None:
    feed("2885", "1000", at(10, 0), "999.95", "1000.05")
    entry = eng.place(req(exits=Exits(trail=D("10"))), at(10, 0))
    stop = next(o for o in eng.orders.values() if o.parent_id == entry.id)
    first = stop.trigger
    feed("2885", "1020", at(10, 1), "1019.95", "1020.05")
    assert stop.trigger is not None and first is not None and stop.trigger > first
    moved = stop.trigger
    feed("2885", "1015", at(10, 2), "1014.95", "1015.05")
    assert stop.trigger == moved
    feed("2885", "1009", at(10, 3), "1008.95", "1009.05")
    assert stop.status is OrderStatus.FILLED


def test_stop_limit_trigger_then_limit(eng: Engine, feed: Feed) -> None:
    feed("2885", "1000", at(10, 0), "999.95", "1000.05")
    o = eng.place(req(order_type=OrderType.SL, trigger=D("1005"), price=D("1006")), at(10, 0))
    assert o.status is OrderStatus.TRIGGER_PENDING
    feed("2885", "1005", at(10, 1), "1004.95", "1005.05")
    assert o.status is OrderStatus.FILLED and o.avg_price <= D(1006)


def test_modify_and_cancel(eng: Engine, feed: Feed) -> None:
    feed("2885", "1000", at(10, 0), "999.95", "1000.05")
    o = eng.place(req(order_type=OrderType.LIMIT, price=D("990")), at(10, 0))
    feed("2885", "1000", at(10, 1), "999.95", "1000.05")
    eng.modify(o.id, at(10, 1), price=D("1000.05"))
    assert o.status is OrderStatus.FILLED
    o2 = eng.place(req(order_type=OrderType.LIMIT, price=D("990")), at(10, 2))
    eng.cancel(o2.id, at(10, 3))
    assert o2.status is OrderStatus.CANCELLED
    with pytest.raises(ValueError):
        eng.cancel(o2.id, at(10, 3))


# ----------------------------------------------------------------- GTT, basket
def test_gtt_oco(eng: Engine, feed: Feed) -> None:
    feed("2885", "1000", at(10, 0), "999.95", "1000.05")
    eng.place(req(qty=10, product=Product.CNC), at(10, 0))
    sell = req(side=Side.SELL, qty=10, product=Product.CNC)
    g = eng.create_gtt(
        "A",
        "2885",
        [(D("1050"), sell), (D("950"), sell)],
        at(10, 1),
        at(10, 1) + timedelta(days=365),
    )
    feed("2885", "1020", at(10, 2), "1019.95", "1020.05")
    assert g.status == "ACTIVE"
    feed("2885", "1050.5", at(10, 3), "1050.45", "1050.55")
    assert g.status == "TRIGGERED"
    assert eng.accounts["A"].holdings["2885"].qty == 0


def test_comb_basket_all_or_none_and_hedge_benefit(eng: Engine, feed: Feed) -> None:
    feed("26000", "25700", at(10, 0))
    feed("C25700", "167", at(10, 0), "166.9", "167.1")
    feed("C25800", "115", at(10, 0), "114.9", "115.1")
    legs = [
        req("C25700", Side.SELL, 65, product=Product.NRML),
        req("C25800", Side.BUY, 65, product=Product.NRML),
    ]
    placed = eng.place_basket(legs, at(10, 0), combined=True)
    assert all(o.status is OrderStatus.FILLED for o in placed)
    assert placed[0].side is Side.BUY  # hedge first
    too_big = [
        req("C25700", Side.SELL, 65 * 20, product=Product.NRML),
        req("C25800", Side.BUY, 65, product=Product.NRML),
    ]
    rej = eng.place_basket(too_big, at(10, 1), combined=True)
    assert all(o.status is OrderStatus.REJECTED for o in rej)


# ----------------------------------------------------------------- session events
def test_mis_square_off_and_day_expiry(eng: Engine, feed: Feed) -> None:
    feed("2885", "1000", at(10, 0), "999.95", "1000.05")
    eng.place(req(qty=10), at(10, 0))
    pending = eng.place(
        req(qty=5, product=Product.CNC, order_type=OrderType.LIMIT, price=D("950")), at(10, 0)
    )
    feed("2885", "1001", at(15, 15), "1000.95", "1001.05")
    eng.on_time(at(15, 15))
    assert eng.position("A", "2885", Product.MIS).qty == 0  # type: ignore[union-attr]
    assert any(o.tag == "AUTO_SQOFF" for o in eng.orders.values())
    eng.on_time(at(15, 31))
    assert pending.status is OrderStatus.EXPIRED


def test_no_new_mis_after_cutoff(eng: Engine, feed: Feed) -> None:
    feed("2885", "1000", at(15, 11), "999.95", "1000.05")
    o = eng.place(req(), at(15, 11))
    assert o.status is OrderStatus.REJECTED and "cut-off" in o.reject_reason


def test_force_flat_at_close_without_liquidity(eng: Engine, feed: Feed) -> None:
    feed("2885", "1000", at(10, 0), "999.95", "1000.05")
    eng.place(req(qty=10), at(10, 0))
    eng.on_time(at(15, 31))  # square-off window missed entirely
    assert eng.position("A", "2885", Product.MIS).qty == 0  # type: ignore[union-attr]


def test_futures_eod_mtm_settles_cash(eng: Engine, feed: Feed) -> None:
    feed("26000", "25700", at(10, 0))
    feed("F1", "25750", at(10, 0), "25749.9", "25750.1")
    o = eng.place(req("F1", qty=65, product=Product.NRML), at(10, 0))
    before = cash(eng)
    eng.end_of_day(at(23, 59), {"F1": o.avg_price + D(100)})
    assert cash(eng) - before == D(100) * 65
    feed("F1", "25900", at(10, 0, day=date(2026, 12, 9)), "25899.9", "25900.1")
    eng.start_of_day(at(9, 0, day=date(2026, 12, 9)))
    eng.close_position("A", "F1", Product.NRML, at(10, 0, day=date(2026, 12, 9)))
    p = eng.position("A", "F1", Product.NRML)
    assert p is None or p.qty == 0


def test_option_premium_cash_flow(eng: Engine, feed: Feed) -> None:
    feed("26000", "25700", at(10, 0))
    feed("C25700", "167", at(10, 0), "166.9", "167.1")
    start = cash(eng)
    o = eng.place(req("C25700", qty=65, product=Product.NRML), at(10, 0))
    paid = start - cash(eng)
    assert paid > o.avg_price * 65  # premium + charges
    assert eng.accounts["A"].margin_used == 0


def _breach(eng: Engine, feed: Feed) -> None:
    eng.limits["A"] = AccountLimits(daily_loss_limit=D("1000"))
    feed("2885", "1000", at(10, 0), "999.95", "1000.05")
    eng.place(req(qty=100), at(10, 0))  # long 100 MIS
    eng.place(req(qty=10, order_type=OrderType.LIMIT, price=D("950")), at(10, 0))  # pending entry
    eng.place(req(side=Side.SELL, qty=100, order_type=OrderType.LIMIT, price=D("1100")), at(10, 0))
    eng.drain_events()
    feed("2885", "990.5", at(10, 5), "990.45", "990.55")
    eng.on_time(at(10, 5))


def test_daily_loss_counts_unrealized_and_charges(eng: Engine, feed: Feed) -> None:
    _breach(eng, feed)
    # price loss alone is 100 x 9.5 = 950 < 1000: the charges already paid push it over the limit
    lim = eng.limits["A"]
    assert lim.loss_breached_at == at(10, 5) and not lim.kill_switch
    (al,) = [e for e in eng.drain_events() if e.kind == "alert"]
    assert al.data["type"] == "daily_loss_limit"
    assert D(al.data["loss"]) >= D("1000") and D(al.data["loss"]) < D("1100")
    assert al.data["day_start_equity"] == "500000"
    assert al.data["response"] == "block_new_entries,cancel_pending_entries"


def test_daily_loss_blocks_entries_cancels_pending_keeps_exits(eng: Engine, feed: Feed) -> None:
    _breach(eng, feed)
    by_px = {o.price: o for o in eng.orders.values() if o.price is not None}
    assert by_px[D("950")].status is OrderStatus.CANCELLED  # pending entry cancelled
    assert by_px[D("1100")].status is OrderStatus.OPEN  # exit (target) still working
    o = eng.place(req(qty=1), at(10, 6))
    assert o.status is OrderStatus.REJECTED and "daily loss limit" in o.reject_reason
    short = eng.place(req(side=Side.SELL, qty=500), at(10, 6))  # would flip to a new short
    assert short.status is OrderStatus.REJECTED
    out = eng.place(req(side=Side.SELL, qty=40), at(10, 6))  # reduces the long: allowed
    assert out.status is not OrderStatus.REJECTED
    feed("2885", "990.5", at(10, 7), "990.45", "990.55")
    assert out.status is OrderStatus.FILLED
    assert eng.position("A", "2885", Product.MIS).qty == 60  # nothing squared off automatically


def test_daily_loss_resets_next_session_but_manual_kill_switch_stays(
    eng: Engine, feed: Feed
) -> None:
    _breach(eng, feed)
    eng.limits["A"].kill_switch = True  # user switched trading off by hand
    eng.start_of_day(at(9, 0) + timedelta(days=1))
    lim = eng.limits["A"]
    assert lim.loss_breached_at is None and lim.kill_switch


def test_daily_loss_breach_survives_snapshot(eng: Engine, feed: Feed, rules: SimRules) -> None:
    import json

    from retcom_market.sim import snapshot

    _breach(eng, feed)
    e2 = Engine(rules)
    snapshot.restore(e2, json.loads(json.dumps(snapshot.dump(eng))))
    assert e2.limits["A"].loss_breached_at == at(10, 5)
    old = snapshot.dump(eng)
    del old["limits"]["A"]["loss_breached_at"]  # snapshot from before M1
    e3 = Engine(rules)
    snapshot.restore(e3, json.loads(json.dumps(old)))
    assert e3.limits["A"].loss_breached_at is None


def test_rules_refuse_auto_square_off_on_daily_loss(rules: SimRules) -> None:
    from pydantic import ValidationError

    from retcom_market.sim.rules import RiskResponse

    assert rules.risk.square_off_on_daily_loss is False
    with pytest.raises(ValidationError):
        RiskResponse.model_validate({"square_off_on_daily_loss": True})


def test_bar_mode_backtest(eng: Engine) -> None:
    eng.use_quote_staleness = False
    eng.on_bar(Bar("2885", at(10, 0), D(1000), D(1001), D(999), D(1000)), at(10, 1))
    o = eng.place(req(order_type=OrderType.LIMIT, price=D("995")), at(10, 1))
    eng.on_bar(Bar("2885", at(10, 1), D(999), D(1000), D("994"), D(996)), at(10, 2))
    assert o.status is OrderStatus.FILLED and o.avg_price == D(995)


def test_engine_is_deterministic(rules: SimRules) -> None:
    def run() -> list[tuple[str, str]]:
        e = Engine(rules)
        for i in instruments():
            e.add_instrument(i)
        e.open_account("A", D("500000"), at(9, 0))
        from sim_helpers import quote

        e.on_quote(quote("2885", "1000", at(10, 0), "999.95", "1000.05"), at(10, 0))
        e.place(
            OrderRequest("A", "2885", Side.BUY, 10, exits=Exits(D("1010"), D("990"))), at(10, 0)
        )
        e.on_quote(quote("2885", "989", at(10, 1), "988.95", "989.05"), at(10, 1))
        return [(ev.kind, str(sorted(ev.data.items()))) for ev in e.drain_events()]

    assert run() == run()


# ----------------------------------------------------------------- settlement
def test_index_option_cash_settlement(eng: Engine, feed: Feed) -> None:
    feed("26000", "25700", at(10, 0))
    feed("C25700", "100", at(10, 0), "99.9", "100.1")
    feed("C25800", "50", at(10, 0), "49.9", "50.1")
    eng.place(req("C25700", qty=65, product=Product.NRML), at(10, 0))
    eng.place(req("C25800", qty=65, product=Product.NRML), at(10, 0))
    before = cash(eng)
    res = settle_expiry(eng, DAY, at(15, 30), {"NIFTY": D("25760")})
    assert {r.action for r in res} == {"CASH", "EXPIRED_OTM"}
    stt = D("60") * 65 * D("0.0015")
    gained = cash(eng) - before
    assert gained == D(60) * 65 - stt - D(20) * D("1.18")


def test_stock_option_physical_delivery(eng: Engine, feed: Feed) -> None:
    feed("2885", "1550", at(10, 0, day=date(2026, 12, 29)))
    feed("RC1500", "50", at(10, 0, day=date(2026, 12, 29)), "49.9", "50.1")
    eng.place(req("RC1500", qty=500, product=Product.NRML), at(10, 0, day=date(2026, 12, 29)))
    res = settle_expiry(
        eng, date(2026, 12, 29), at(15, 30, day=date(2026, 12, 29)), {"RELIANCE": D("1550")}
    )
    assert res[0].action == "PHYSICAL_BUY"
    assert eng.accounts["A"].holdings["2885"].qty == 500


def test_short_call_without_shares_is_short_delivery(eng: Engine, feed: Feed) -> None:
    d = date(2026, 12, 29)
    feed("2885", "1490", at(10, 0, day=d))
    feed("RC1500", "10", at(10, 0, day=d), "9.95", "10.05")
    eng.accounts["A"].deposit(at(9, 0, day=d), D("5000000"))
    o = eng.place(req("RC1500", Side.SELL, 500, product=Product.NRML), at(10, 0, day=d))
    assert o.status is OrderStatus.FILLED, o.reject_reason
    res = settle_expiry(eng, d, at(15, 30, day=d), {"RELIANCE": D("1600")})
    assert res[0].action == "SHORT_DELIVERY"


def test_mcx_option_devolves_into_future(eng: Engine, feed: Feed) -> None:
    feed("GOLDF", "131000", at(10, 0))
    feed("GOLDC", "1200", at(10, 0), "1199.5", "1200.5")
    eng.place(req("GOLDC", qty=1, product=Product.NRML), at(10, 0))
    res = settle_expiry(eng, DAY, at(23, 55), {"GOLD": D("131000")}, {"GOLDC": "GOLDF"})
    assert res[0].action == "DEVOLVE"
    assert eng.position("A", "GOLDF", Product.NRML).qty == 1  # type: ignore[union-attr]


def test_mcx_physical_future_closed_before_tender(eng: Engine, feed: Feed) -> None:
    eng.accounts["A"].deposit(at(9, 0), D("5000000"))
    feed("GOLDF", "131000", at(10, 0), "130999", "131001")
    o = eng.place(req("GOLDF", qty=1, product=Product.NRML), at(10, 0))
    assert o.status is OrderStatus.FILLED, o.reject_reason
    assert force_close_before_tender(eng, DAY, at(10, 1)) == 0
    assert force_close_before_tender(eng, date(2027, 2, 3), at(10, 1)) == 1


def test_corporate_actions(eng: Engine, feed: Feed) -> None:
    feed("2885", "1000", at(10, 0), "999.95", "1000.05")
    eng.place(req(qty=10, product=Product.CNC), at(10, 0))
    h = eng.accounts["A"].holdings["2885"]
    cost = h.avg_price * h.qty
    apply_corporate_action(eng, CorporateAction("2885", CAType.SPLIT, DAY, ratio=D(5)), at(18, 0))
    assert h.qty == 50 and h.avg_price * h.qty == cost
    apply_corporate_action(eng, CorporateAction("2885", CAType.BONUS, DAY, ratio=D(1)), at(18, 0))
    assert h.qty == 100
    before = cash(eng)
    apply_corporate_action(
        eng, CorporateAction("2885", CAType.DIVIDEND, DAY, amount=D("2.5")), at(18, 0)
    )
    assert cash(eng) - before == D(250)
    with pytest.raises(ValueError):
        apply_corporate_action(
            eng, CorporateAction("2885", CAType.SPLIT, DAY, ratio=D(0)), at(18, 0)
        )


# ----------------------------------------------------------------- snapshot / warm start
def test_snapshot_restore_continues_identically(rules: SimRules) -> None:
    import json

    from sim_helpers import quote

    from retcom_market.sim import snapshot

    def fresh() -> Engine:
        e = Engine(rules)
        for i in instruments():
            e.add_instrument(i)
        return e

    def first_half(e: Engine) -> None:
        e.open_account("A", D("500000"), at(9, 0))
        e.on_quote(quote("2885", "1000", at(10, 0), "999.95", "1000.05"), at(10, 0))
        e.place(
            OrderRequest("A", "2885", Side.BUY, 10, exits=Exits(D("1010"), D("990"), None)),
            at(10, 0),
        )
        e.place(OrderRequest("A", "2885", Side.BUY, 5, product=Product.CNC), at(10, 0))
        e.place(
            OrderRequest(
                "A",
                "2885",
                Side.BUY,
                3,
                order_type=OrderType.LIMIT,
                price=D("995"),
                client_key="k1",
            ),
            at(10, 0),
        )
        sell = OrderRequest("A", "2885", Side.SELL, 5, product=Product.CNC)
        e.create_gtt("A", "2885", [(D("1100"), sell)], at(10, 0), at(10, 0) + timedelta(days=30))

    def second_half(e: Engine) -> list[tuple[str, str]]:
        e.on_quote(quote("2885", "994", at(10, 5), "993.95", "994.05"), at(10, 5))
        e.on_quote(quote("2885", "1011", at(10, 6), "1010.95", "1011.05"), at(10, 6))
        e.place(
            OrderRequest(
                "A",
                "2885",
                Side.BUY,
                3,
                order_type=OrderType.LIMIT,
                price=D("995"),
                client_key="k1",
            ),
            at(10, 7),
        )
        e.on_time(at(15, 20))
        return [(ev.kind, str(sorted(ev.data.items()))) for ev in e.drain_events()]

    a = fresh()
    first_half(a)
    a.drain_events()
    blob = json.dumps(snapshot.dump(a))
    b = fresh()
    snapshot.restore(b, json.loads(blob))
    b.on_quote(quote("2885", "1000", at(10, 0), "999.95", "1000.05"), at(10, 0))
    a_ev = second_half(a)
    b_ev = second_half(b)
    assert a_ev == b_ev
    assert a.accounts["A"].cash == b.accounts["A"].cash
    assert snapshot.dump(a) == snapshot.dump(b)
    with pytest.raises(ValueError):
        snapshot.restore(b, json.loads(blob))


# ------------------------------------------- changed orders and baskets (RQA-0011, 0013, 0014)
def price_1000(eng: Engine, feed: Feed) -> None:
    """One quote for the whole test: its age does not matter here."""
    eng.use_quote_staleness = False
    feed("2885", "1000", at(10, 0), "999.95", "1000.05")


def hold(eng: Engine, feed: Feed, qty: int) -> None:
    """Own ``qty`` delivery shares; price 1000."""
    price_1000(eng, feed)
    o = eng.place(req(qty=qty, product=Product.CNC), at(10, 0))
    assert o.status is OrderStatus.FILLED


def cnc_sell(qty: int, price: str | None = None) -> OrderRequest:
    kind = OrderType.MARKET if price is None else OrderType.LIMIT
    limit = None if price is None else D(price)
    return req(side=Side.SELL, qty=qty, product=Product.CNC, order_type=kind, price=limit)


def limit_buy(eng: Engine, qty: int = 10, price: str = "990", **kw: object) -> Order:
    o = eng.place(req(qty=qty, order_type=OrderType.LIMIT, price=D(price), **kw), at(10, 1))
    assert o.status is OrderStatus.OPEN
    return o


def refused(eng: Engine, o: Order, msg: str, **change: object) -> None:
    before = (o.qty, o.price, o.trigger, o.status)
    with pytest.raises(OrderError, match=msg):
        eng.modify(o.id, at(10, 2), **change)  # type: ignore[arg-type]
    assert (o.qty, o.price, o.trigger, o.status) == before


@pytest.mark.parametrize(
    ("own", "legs"),
    [
        (0, [cnc_sell(5)]),
        (5, [cnc_sell(3), cnc_sell(3)]),  # each leg alone would be fine
        (0, [req(qty=5, product=Product.CNC), cnc_sell(5)]),  # the buy may not fill first
    ],
)
def test_comb_basket_needs_the_shares(
    eng: Engine, feed: Feed, own: int, legs: list[OrderRequest]
) -> None:
    hold(eng, feed, 1)
    if own:
        hold(eng, feed, own - 1)
    else:
        eng.place(cnc_sell(1), at(10, 0))
    placed = eng.place_basket(legs, at(10, 1), combined=True)
    assert [o.status for o in placed] == [OrderStatus.REJECTED] * len(legs)
    assert "holdings" in placed[0].reject_reason
    assert eng.accounts["A"].holdings["2885"].qty == own


def test_comb_basket_counts_shares_in_open_sells(eng: Engine, feed: Feed) -> None:
    hold(eng, feed, 5)
    eng.place(cnc_sell(3, "1050"), at(10, 1))
    assert eng.place_basket([cnc_sell(3)], at(10, 2), True)[0].status is OrderStatus.REJECTED
    assert eng.place_basket([cnc_sell(2)], at(10, 2), True)[0].status is OrderStatus.FILLED


def test_comb_basket_delivery_buys_need_full_cash(eng: Engine, feed: Feed) -> None:
    price_1000(eng, feed)
    big = [req(qty=300, product=Product.CNC), req(qty=300, product=Product.CNC)]  # 6 lakh of 5
    assert {o.status for o in eng.place_basket(big, at(10, 1), True)} == {OrderStatus.REJECTED}
    ok = [req(qty=200, product=Product.CNC), req(qty=200, product=Product.CNC)]
    assert {o.status for o in eng.place_basket(ok, at(10, 2), True)} == {OrderStatus.FILLED}
    assert cash(eng) > 0


def test_change_cannot_sell_more_than_held(eng: Engine, feed: Feed) -> None:
    hold(eng, feed, 5)
    o = eng.place(cnc_sell(4, "1050"), at(10, 1))
    refused(eng, o, "holdings", qty=10)
    refused(eng, o, "holdings", qty=10, price=D("999"))
    eng.modify(o.id, at(10, 2), qty=5)  # the order itself is not counted twice
    eng.modify(o.id, at(10, 2), price=D("999"))
    assert o.status is OrderStatus.FILLED and eng.accounts["A"].holdings["2885"].qty == 0


def test_change_needs_funds(eng: Engine, feed: Feed) -> None:
    price_1000(eng, feed)
    o = limit_buy(eng, product=Product.CNC)
    refused(eng, o, "insufficient funds", qty=5000)
    eng.modify(o.id, at(10, 2), qty=20)
    assert o.qty == 20


def test_change_follows_the_account_limits(eng: Engine, feed: Feed) -> None:
    price_1000(eng, feed)
    o = limit_buy(eng)
    refused(eng, o, "too far", price=D("1500"))
    eng.limits["A"] = AccountLimits(max_order_value=D("15000"), max_open_orders=1)
    refused(eng, o, "account limit", qty=20)
    eng.modify(o.id, at(10, 2), qty=12)  # the only open order does not block its own change
    eng.limits["A"] = AccountLimits(kill_switch=True)
    refused(eng, o, "kill switch", price=D("991"))
    refused(eng, o, "kill switch", qty=13)
    eng.modify(o.id, at(10, 3), qty=5)  # less risk is always allowed
    assert o.qty == 5


def test_change_after_the_loss_limit(eng: Engine, feed: Feed) -> None:
    price_1000(eng, feed)
    entry = limit_buy(eng)
    eng.place(req(qty=10), at(10, 1))
    way_out = eng.place(req(side=Side.SELL, order_type=OrderType.LIMIT, price=D("1050")), at(10, 1))
    eng.limits["A"] = AccountLimits(loss_breached_at=at(10, 1))
    refused(eng, entry, "daily loss limit", price=D("995"))
    eng.modify(way_out.id, at(10, 2), price=D("1040"))
    assert way_out.price == D("1040")


def test_target_and_stop_of_delivery_shares_can_be_moved(eng: Engine, feed: Feed) -> None:
    price_1000(eng, feed)
    exits = Exits(target=D("1100"), stop=D("950"))
    eng.place(req(qty=5, product=Product.CNC, exits=exits), at(10, 0))
    target = next(o for o in eng.orders.values() if o.tag == "TARGET")
    stop = next(o for o in eng.orders.values() if o.tag == "STOP")
    eng.modify(target.id, at(10, 1), price=D("1250"))  # 25% away: fine for an exit
    eng.modify(stop.id, at(10, 1), trigger=D("960"))
    refused(eng, target, "holdings", qty=6)
    feed("2885", "959", at(10, 2), "958.95", "959.05")
    assert stop.status is OrderStatus.FILLED and target.status is OrderStatus.CANCELLED


def test_change_of_a_triggered_stop_limit(eng: Engine, feed: Feed) -> None:
    price_1000(eng, feed)
    o = eng.place(req(order_type=OrderType.SL, trigger=D("1005"), price=D("1006")), at(10, 0))
    feed("2885", "1010", at(10, 1), "1009.95", "1010.05")  # triggered, limit not reached
    assert o.triggered and o.status is OrderStatus.OPEN
    eng.modify(o.id, at(10, 2), price=D("1011"))
    assert o.status is OrderStatus.FILLED


def test_change_of_an_after_market_order(eng: Engine, feed: Feed) -> None:
    feed("2885", "1000", at(15, 0), "999.95", "1000.05")
    o = eng.place(
        req(product=Product.CNC, order_type=OrderType.LIMIT, price=D("990"), amo=True), at(18, 0)
    )
    assert o.status is OrderStatus.AMO
    eng.modify(o.id, at(18, 1), price=D("995"))
    with pytest.raises(OrderError, match="insufficient funds"):
        eng.modify(o.id, at(18, 2), qty=5000)
    assert (o.qty, o.price, o.status) == (10, D("995"), OrderStatus.AMO)


def test_no_larger_intraday_order_after_the_cutoff(eng: Engine, feed: Feed) -> None:
    price_1000(eng, feed)
    o = limit_buy(eng)
    s = eng.rules.session(eng.instruments["2885"].exchange, DAY)
    assert s is not None
    with pytest.raises(OrderError, match="cut-off"):
        eng.modify(o.id, s.mis_no_new_after, qty=20)
    eng.modify(o.id, s.mis_no_new_after, qty=5)
    assert o.qty == 5


def _break_matching(eng: Engine, monkeypatch: pytest.MonkeyPatch, bad: Order) -> None:
    real = eng._fill

    def fill(o: Order, *a: object) -> object:
        if o is bad:
            raise ValueError("planted")
        return real(o, *a)  # type: ignore[arg-type]

    monkeypatch.setattr(eng, "_fill", fill)


def test_error_in_one_order_stops_only_that_order(
    eng: Engine, feed: Feed, monkeypatch: pytest.MonkeyPatch
) -> None:
    price_1000(eng, feed)
    bad, good = limit_buy(eng), limit_buy(eng)
    _break_matching(eng, monkeypatch, bad)
    seen: list[tuple[str, str]] = []
    eng.on_order_error = lambda o, e: seen.append((o.id, str(e)))
    feed("2885", "989", at(10, 2), "988.95", "989.05")
    feed("2885", "988", at(10, 3), "987.95", "988.05")
    assert good.status is OrderStatus.FILLED
    assert (
        bad.status is OrderStatus.REJECTED and bad.reject_reason == "stopped by an internal error"
    )
    assert seen == [(bad.id, "planted")]  # once, not on every tick


def test_backtests_still_see_the_error(
    eng: Engine, feed: Feed, monkeypatch: pytest.MonkeyPatch
) -> None:
    price_1000(eng, feed)
    _break_matching(eng, monkeypatch, limit_buy(eng))
    with pytest.raises(ValueError, match="planted"):
        feed("2885", "989", at(10, 2), "988.95", "989.05")


# ---------------------- waiting orders, exits, after-market release (RQA-0012, 0015, 0016)
LOT = 65
NEXT_DAY = timedelta(days=1)


def option_100(eng: Engine, feed: Feed, funds: str) -> None:
    """Call at 100, index at 25,700, account with ``funds``."""
    eng.use_quote_staleness = False
    feed("26000", "25700", at(10, 0))
    feed("C25700", "100", at(10, 0), "99.9", "100.1")
    eng.post_cash("A", at(10, 0), Entry.DEPOSIT, D(funds) - cash(eng), "test")


def call(side: Side, qty: int = LOT, price: str | None = None, **kw: object) -> OrderRequest:
    if price is not None:
        kw |= {"order_type": OrderType.LIMIT, "price": D(price)}
    return req("C25700", side, qty, product=Product.NRML, **kw)


def calls_held(eng: Engine) -> int:
    p = eng.position("A", "C25700", Product.NRML)
    return p.qty if p else 0


def test_waiting_delivery_buys_reserve_their_cash(eng: Engine, feed: Feed) -> None:
    price_1000(eng, feed)
    a = limit_buy(eng, 400, product=Product.CNC)  # 396,000 of 500,000
    assert eng.available("A") == D("104000")
    b = eng.place(
        req(qty=400, product=Product.CNC, order_type=OrderType.LIMIT, price=D("990")), at(10, 1)
    )
    assert b.status is OrderStatus.REJECTED and "insufficient funds" in b.reject_reason
    eng.modify(a.id, at(10, 2), price=D("991"))  # its own reservation does not block it
    eng.cancel(a.id, at(10, 3))
    assert eng.available("A") == D("500000")


def test_waiting_option_buys_reserve_the_premium(eng: Engine, feed: Feed) -> None:
    option_100(eng, feed, "10000")
    st = [eng.place(call(Side.BUY, price="95"), at(10, 1)).status for _ in range(2)]
    assert st == [OrderStatus.OPEN, OrderStatus.REJECTED]


def test_cash_gone_before_the_fill(eng: Engine, feed: Feed) -> None:
    price_1000(eng, feed)
    o = limit_buy(eng, 400, product=Product.CNC)
    eng.post_cash("A", at(10, 1), Entry.CHARGES, D("-300000"), "test")
    feed("2885", "989", at(10, 2), "988.95", "989.05")
    assert o.status is OrderStatus.REJECTED and "about to fill" in o.reject_reason
    assert cash(eng) == D("200000")


def test_second_waiting_exit_needs_margin(eng: Engine, feed: Feed) -> None:
    option_100(eng, feed, "20000")
    eng.place(call(Side.BUY), at(10, 0))
    a = eng.place(call(Side.SELL, price="110"), at(10, 1))
    b = eng.place(call(Side.SELL, price="111"), at(10, 1))
    assert a.status is OrderStatus.OPEN
    assert b.status is OrderStatus.REJECTED and "already close this position" in b.reject_reason
    now = eng.place(call(Side.SELL), at(10, 2))  # closing now is never held back by a waiting exit
    assert now.status is OrderStatus.FILLED and calls_held(eng) == 0
    feed("C25700", "112", at(10, 3), "111.9", "112.1")
    assert a.status is OrderStatus.REJECTED and calls_held(eng) == 0


def test_two_half_exits_are_fine(eng: Engine, feed: Feed) -> None:
    option_100(eng, feed, "20000")
    eng.place(call(Side.BUY, 2 * LOT), at(10, 0))
    for px in ("110", "111"):
        assert eng.place(call(Side.SELL, price=px), at(10, 1)).status is OrderStatus.OPEN
    feed("C25700", "112", at(10, 3), "111.9", "112.1")
    assert calls_held(eng) == 0


def test_second_exit_with_enough_margin_may_open_a_short(eng: Engine, feed: Feed) -> None:
    option_100(eng, feed, "500000")
    eng.place(call(Side.BUY), at(10, 0))
    for px in ("110", "111"):
        assert eng.place(call(Side.SELL, price=px), at(10, 1)).status is OrderStatus.OPEN


def test_stop_follows_a_part_sale(eng: Engine, feed: Feed) -> None:
    option_100(eng, feed, "500000")
    eng.place(call(Side.BUY, 2 * LOT, exits=Exits(target=D("150"), stop=D("80"))), at(10, 0))
    eng.place(call(Side.SELL), at(10, 1))
    exits = {o.tag: o for o in eng.orders.values() if o.tag in ("TARGET", "STOP")}
    assert {t: o.remaining for t, o in exits.items()} == {"TARGET": LOT, "STOP": LOT}
    feed("C25700", "79", at(10, 2), "78.9", "79.1")
    assert exits["STOP"].status is OrderStatus.FILLED and calls_held(eng) == 0
    assert exits["TARGET"].status is OrderStatus.CANCELLED


def test_oldest_entry_gives_way_first(eng: Engine, feed: Feed) -> None:
    option_100(eng, feed, "500000")
    for stop in ("80", "85"):
        eng.place(call(Side.BUY, exits=Exits(stop=D(stop))), at(10, 0))
    eng.place(call(Side.SELL), at(10, 1))
    left = [(o.trigger, o.status) for o in eng.orders.values() if o.tag == "STOP"]
    assert left == [
        (D("80"), OrderStatus.CANCELLED),
        (D("85"), OrderStatus.TRIGGER_PENDING),
    ]


def test_delivery_with_target_and_stop_can_be_closed(eng: Engine, feed: Feed) -> None:
    price_1000(eng, feed)
    ex = Exits(target=D("1100"), stop=D("950"))
    eng.place(req(product=Product.CNC, exits=ex), at(10, 0))
    c = eng.close_position("A", "2885", Product.CNC, at(10, 1))
    assert c is not None and c.status is OrderStatus.FILLED
    assert all(o.status.is_final for o in eng.orders.values())


def test_own_exit_does_not_block_moving_the_stop(eng: Engine, feed: Feed) -> None:
    option_100(eng, feed, "20000")
    eng.place(call(Side.BUY, exits=Exits(stop=D("80"))), at(10, 0))
    assert eng.place(call(Side.SELL, price="110"), at(10, 1)).status is OrderStatus.OPEN
    stop = next(o for o in eng.orders.values() if o.tag == "STOP")
    eng.modify(stop.id, at(10, 2), trigger=D("85"))
    assert stop.trigger == D("85")


def after_market(eng: Engine, feed: Feed, **kw: object) -> Order:
    feed("2885", "1000", at(15, 0), "999.95", "1000.05")
    o = eng.place(req(product=Product.CNC, amo=True, **kw), at(18, 0))
    assert o.status is OrderStatus.AMO
    return o


def open_next_day(eng: Engine, feed: Feed, price: str = "1000") -> None:
    t = at(9, 15, 1) + NEXT_DAY
    eng.start_of_day(at(8, 55) + NEXT_DAY)
    eng.on_time(t)
    feed("2885", price, t, price, price)


@pytest.mark.parametrize(
    ("limits", "msg"),
    [
        ({"kill_switch": True}, "kill switch"),
        ({"max_order_value": D("5000")}, "account limit"),
    ],
)
def test_after_market_order_meets_the_limits_at_the_open(
    eng: Engine, feed: Feed, limits: dict[str, object], msg: str
) -> None:
    o = after_market(eng, feed)
    for k, v in limits.items():
        setattr(eng.limits["A"], k, v)
    open_next_day(eng, feed)
    assert o.status is OrderStatus.REJECTED and msg in o.reject_reason
    assert cash(eng) == D("500000")


def test_after_market_order_without_the_cash_at_the_open(eng: Engine, feed: Feed) -> None:
    o = after_market(eng, feed)
    eng.post_cash("A", at(20, 0), Entry.CHARGES, D("-495000"), "test")
    open_next_day(eng, feed)
    assert o.status is OrderStatus.REJECTED and "insufficient funds" in o.reject_reason


def test_after_market_orders_reserve_cash_together(eng: Engine, feed: Feed) -> None:
    after_market(eng, feed, qty=300)
    b = eng.place(req(qty=300, product=Product.CNC, amo=True), at(18, 1))
    assert b.status is OrderStatus.REJECTED and "insufficient funds" in b.reject_reason


def test_after_market_order_survives_a_price_gap(eng: Engine, feed: Feed) -> None:
    """A gap at the open is no reason to refuse: only the account is checked again."""
    o = after_market(eng, feed, order_type=OrderType.LIMIT, price=D("1010"))
    open_next_day(eng, feed, "900")
    assert o.status is OrderStatus.FILLED


def test_after_market_order_released_before_any_price(eng: Engine, feed: Feed) -> None:
    """Engine restarted in the night: no quote yet at 09:15. The check is done at the fill."""
    o = after_market(eng, feed)
    eng.quotes.clear()
    open_next_day(eng, feed)
    assert o.status is OrderStatus.FILLED

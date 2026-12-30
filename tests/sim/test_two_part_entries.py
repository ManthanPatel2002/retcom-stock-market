"""One pick, two delivery entries on the same share: same stop, one target each. The auto trader
does this for picks with two targets, so each part has to keep its own exits."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from sim_helpers import DAY, at

from retcom_market.sim.account import Entry
from retcom_market.sim.engine import AccountLimits, Engine, Exits, OrderError, OrderRequest
from retcom_market.sim.types import (
    Level,
    Order,
    OrderStatus,
    OrderType,
    Product,
    Quote,
    Side,
)

D = Decimal
Feed = Callable[..., None]
TEN = at(10, 0)
STOP = D("950")
PARTS = ((4, D("1040")), (6, D("1100")))


def entry(eng: Engine, n: int, now: datetime = TEN, size: int = 1, **kw: object) -> Order:
    qty, target = PARTS[n]
    args: dict[str, object] = {"order_type": OrderType.LIMIT, "price": D("1000.05")}
    args |= {"product": Product.CNC, "tag": "rec:7", "exits": Exits(target=target, stop=STOP)}
    r = OrderRequest("A", "2885", Side.BUY, qty * size, **(args | kw))  # type: ignore[arg-type]
    return eng.place(r, now)


def both(eng: Engine, feed: Feed) -> tuple[Order, Order]:
    feed("2885", "1000", at(10, 0), "999.95", "1000.05")
    a, b = entry(eng, 0), entry(eng, 1)
    assert a.status is b.status is OrderStatus.FILLED
    return a, b


def exits(eng: Engine, parent: Order) -> dict[str, Order]:
    return {o.tag: o for o in eng.orders.values() if o.parent_id == parent.id}


def held(eng: Engine) -> int:
    h = eng.accounts["A"].holdings.get("2885")
    return h.qty if h else 0


def open_sizes(eng: Engine, parent: Order) -> dict[str, int]:
    return {t: o.remaining for t, o in exits(eng, parent).items() if not o.status.is_final}


def test_first_target_leaves_the_second_part_alone(eng: Engine, feed: Feed) -> None:
    a, b = both(eng, feed)
    assert open_sizes(eng, a) == {"TARGET": 4, "STOP": 4}
    feed("2885", "1041", at(11, 0), "1040.95", "1041.05")
    assert held(eng) == 6
    assert open_sizes(eng, a) == {}
    assert open_sizes(eng, b) == {"TARGET": 6, "STOP": 6}


@pytest.mark.parametrize(("hit", "price"), [(0, "1041"), (1, "1101")])
def test_part_fill_of_a_target_shrinks_only_its_own_stop(
    eng: Engine, feed: Feed, hit: int, price: str
) -> None:
    pair = both(eng, feed)
    target = exits(eng, pair[hit])["TARGET"]
    if hit == 1:  # keep the first part open: its target is further away now
        eng.modify(exits(eng, pair[0])["TARGET"].id, at(10, 30), price=D("1150"))
    bid = D(price)
    eng.on_quote(
        Quote("2885", at(11, 0), bid, bids=(Level(bid, 1),), asks=(Level(bid + 1, 50),)), at(11, 0)
    )
    own, other = pair[hit], pair[1 - hit]
    if target.status is OrderStatus.PARTIAL:
        assert open_sizes(eng, own)["STOP"] == target.remaining
    else:
        assert open_sizes(eng, own) == {}
    size = PARTS[1 - hit][0]
    assert open_sizes(eng, other) == {"TARGET": size, "STOP": size}


def test_the_shared_stop_closes_both_parts_and_nothing_more(eng: Engine, feed: Feed) -> None:
    a, b = both(eng, feed)
    feed("2885", "945", at(11, 0), "944.95", "945.05")
    feed("2885", "944", at(11, 1), "943.95", "944.05")
    assert held(eng) == 0
    assert open_sizes(eng, a) == open_sizes(eng, b) == {}
    assert [exits(eng, x)["STOP"].status for x in (a, b)] == [OrderStatus.FILLED] * 2


def test_second_part_still_waiting(eng: Engine, feed: Feed) -> None:
    """Only part one is in: its exits cover part one, and its stop does not touch the entry."""
    feed("2885", "1000", at(10, 0), "999.95", "1000.05")
    a = entry(eng, 0)
    b = entry(eng, 1, price=D("990"))
    assert (a.status, b.status) == (OrderStatus.FILLED, OrderStatus.OPEN)
    assert open_sizes(eng, a) == {"TARGET": 4, "STOP": 4}
    feed("2885", "1041", at(11, 0), "1040.95", "1041.05")
    assert held(eng) == 0 and b.status is OrderStatus.OPEN
    feed("2885", "989", at(11, 5), "988.95", "989.05")
    assert open_sizes(eng, b) == {"TARGET": 6, "STOP": 6}


@pytest.mark.parametrize("end", ["cancel", "expiry", "reject"])
def test_reserved_cash_comes_back(eng: Engine, feed: Feed, end: str) -> None:
    feed("2885", "1000", at(10, 0), "999.95", "1000.05")
    free = eng.available("A")
    low = [entry(eng, n, price=D("990")) for n in (0, 1)]
    assert eng.available("A") == free - 990 * 10
    if end == "cancel":
        for o in low:
            eng.cancel(o.id, at(10, 5))
    elif end == "expiry":
        eng.on_time(at(15, 31))
        assert {o.status for o in low} == {OrderStatus.EXPIRED}
    else:
        for o in low:
            eng.cancel(o.id, at(10, 5))
        eng.limits["A"] = AccountLimits(kill_switch=True)
        assert entry(eng, 0, at(10, 6), price=D("990")).status is OrderStatus.REJECTED
    assert eng.available("A") == free


def test_unfilled_parts_can_be_sent_again_the_next_day(eng: Engine, feed: Feed) -> None:
    feed("2885", "1000", at(10, 0), "999.95", "1000.05")
    size = int(eng.available("A") / 990 / 10)  # so big that the cash is there only once
    nxt = at(10, 0, day=DAY + timedelta(days=1))
    for now in (at(10, 0), nxt):
        feed("2885", "1000", now, "999.95", "1000.05")
        pair = [entry(eng, n, now, size, price=D("990")) for n in (0, 1)]
        assert {o.status for o in pair} == {OrderStatus.OPEN}
        eng.on_time(now.replace(hour=15, minute=31))
        assert {o.status for o in pair} == {OrderStatus.EXPIRED}


@pytest.mark.parametrize("blocked", [None, "loss limit", "no cash"])
def test_time_exit_moves_the_target_through_the_market(
    eng: Engine, feed: Feed, blocked: str | None
) -> None:
    """Last holding day: the target is moved to 1% below the last price. It has to sell now, at the
    market price, and take its stop away, also without cash or after the daily loss limit."""
    a, b = both(eng, feed)
    feed("2885", "1041", at(11, 0), "1040.95", "1041.05")
    feed("2885", "1020", at(15, 15), "1019.95", "1020.05")
    if blocked == "loss limit":
        eng.limits["A"] = AccountLimits(daily_loss_limit=D(1), loss_breached_at=at(12, 0))
    elif blocked == "no cash":
        eng.post_cash("A", at(12, 0), Entry.WITHDRAW, -eng.accounts["A"].cash, "test")
    o = exits(eng, b)["TARGET"]
    eng.modify(o.id, at(15, 15), price=D("1009.8"))
    assert o.status is OrderStatus.FILLED and o.avg_price == D("1019.95")
    assert exits(eng, b)["STOP"].status is OrderStatus.CANCELLED
    assert held(eng) == 0 and open_sizes(eng, a) == {}


def test_kill_switch_holds_the_time_exit_but_not_the_stop(eng: Engine, feed: Feed) -> None:
    """The kill switch blocks every order that is sent, also this one. The stop keeps working, and
    the exit goes through as soon as the switch is off."""
    _, b = both(eng, feed)
    feed("2885", "1020", at(15, 15), "1019.95", "1020.05")
    eng.limits["A"] = AccountLimits(kill_switch=True)
    target = exits(eng, b)["TARGET"]
    with pytest.raises(OrderError, match="kill switch"):
        eng.modify(target.id, at(15, 15), price=D("1009.8"))
    assert open_sizes(eng, b) == {"TARGET": 6, "STOP": 6} and target.price == D("1100")
    eng.limits["A"] = AccountLimits()
    feed("2885", "1020", at(15, 16), "1019.95", "1020.05")
    eng.modify(target.id, at(15, 16), price=D("1009.8"))
    assert target.status is OrderStatus.FILLED and held(eng) == 4
    feed("2885", "945", at(15, 17), "944.95", "945.05")
    assert held(eng) == 0


def test_after_market_parts_open_together(eng: Engine, feed: Feed) -> None:
    pair = [entry(eng, n, at(8, 0), amo=True) for n in (0, 1)]
    assert {o.status for o in pair} == {OrderStatus.AMO}
    feed("2885", "1000", at(9, 15, 1), "999.95", "1000.05")
    eng.on_time(at(9, 15, 1))
    assert {o.status for o in pair} == {OrderStatus.FILLED}
    assert [open_sizes(eng, o) for o in pair] == [{"TARGET": q, "STOP": q} for q, _ in PARTS]

from datetime import UTC, datetime, time, timedelta
from decimal import Decimal

import pytest

from retcom_market.advisor.costs import Segment
from retcom_market.advisor.indicators import Bar
from retcom_market.advisor.paper import PaperInput, simulate
from retcom_market.advisor.rules import default_rules

D = Decimal
R = default_rules()
T0 = datetime(2026, 12, 7, 4, 0, tzinfo=UTC)  # 09:30 IST


def bar(i, o, h, lo, c, step=timedelta(days=1)):
    return Bar(T0 + step * i, D(o), D(h), D(lo), D(c), 1000)


def inp(**over):
    base = dict(
        side="buy",
        entry_type="stop",
        entry=D(100),
        stop=D(95),
        targets=((D(110), 50), (D(115), 50)),
        quantity=100,
        created_at=T0,
        valid_until=T0 + timedelta(days=3),
        timeframe="swing",
        segment=Segment.DELIVERY,
        holding_days_max=20,
        impact_cost_pct=D(0),
        invalidation_rule="CLOSE_BELOW(94)",
    )
    base.update(over)
    return PaperInput(**base)


def test_entry_partial_target_then_final_target_net_of_charges():
    bars = [bar(0, 99, 101, 98, 100), bar(1, 101, 111, 100, 109), bar(2, 109, 116, 108, 115)]
    r = simulate(inp(), bars, R)
    assert r.status == "closed" and r.entry_price == D(100)
    assert [e[1] for e in r.events] == ["entry", "target", "target"]
    assert r.gross_pnl == D(50 * 10 + 50 * 15)
    assert r.net_pnl is not None and r.net_pnl < r.gross_pnl  # charges deducted
    assert r.r_multiple == r.net_pnl / D(500)


def test_stop_counts_first_when_both_hit_same_bar():
    bars = [bar(0, 99, 101, 98, 100), bar(1, 100, 112, 94, 105)]
    r = simulate(inp(), bars, R)
    assert r.status == "stopped" and r.exit_reason == "stop"
    assert r.gross_pnl == D(-500)


def test_gap_through_stop_fills_at_open_and_gap_entry_fills_worse():
    bars = [bar(0, 102, 103, 101, 102), bar(1, 90, 92, 89, 91)]
    r = simulate(inp(), bars, R)
    assert r.entry_price == D(102)  # gapped above stop-entry -> open
    assert r.events[-1][2] == D(90)  # gapped below stop -> open


def test_expiry_when_entry_not_hit():
    bars = [bar(i, 97, 98, 96, 97) for i in range(5)]
    r = simulate(inp(), bars, R)
    assert r.status == "expired" and r.net_pnl is None


def test_invalidation_and_time_stop():
    bars = [bar(0, 99, 101, 98, 100), bar(1, 99, 100, 95.5, 96)]
    r = simulate(inp(invalidation_rule="CLOSE_BELOW(97)"), bars, R)
    assert r.status == "invalidated" and r.events[-1][2] == D(96)
    flat = [bar(0, 99, 101, 98, 100)] + [bar(i, 100, 101, 99, 100) for i in range(1, 6)]
    r2 = simulate(inp(holding_days_max=3), flat, R)
    assert r2.exit_reason == "time_stop" and len(r2.events) == 2


def test_short_side_and_slippage():
    bars = [bar(0, 101, 102, 99, 100), bar(1, 100, 100, 89, 90)]
    p = inp(
        side="sell",
        entry=D(100),
        stop=D(105),
        targets=((D(90), 100),),
        invalidation_rule="CLOSE_ABOVE(106)",
        impact_cost_pct=D("0.1"),
    )
    r = simulate(p, bars, R)
    assert r.entry_price == D(100) * D("0.999")
    assert r.status == "closed" and r.gross_pnl == (D("99.9") - D(90)) * 100


def test_intraday_square_off_at_flat_by():
    m = timedelta(minutes=15)
    t0 = datetime(2026, 12, 7, 4, 0, tzinfo=UTC)  # 09:30 IST
    bars = [Bar(t0 + m * i, D(100), D(101), D(99.5), D(100.5), 10) for i in range(25)]
    p = inp(
        timeframe="intraday",
        created_at=t0,
        valid_until=t0 + timedelta(hours=5),
        targets=((D(120), 100),),
        flat_by=time(15, 15),
    )
    r = simulate(p, bars, R)
    assert r.exit_reason == "intraday_square_off"
    assert r.exit_at is not None and r.exit_at.astimezone().hour >= 0
    assert r.charges is not None and "stt" in r.charges


def test_zero_quantity_rejected():
    with pytest.raises(ValueError):
        simulate(inp(quantity=0), [], R)

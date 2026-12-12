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


# Fill prices come from the simulator's bar model (sim/fills.py, sim/defaults/paper_rules.toml):
# market/stop fills move against the order by max(equity half-spread 5 bps + slippage 2 bps,
# impact_cost_pct) and round to the 0.05 tick adversely. 100 -> 100.07 -> 100.10 (buy);
# 95 -> 94.9335 -> 94.90 (sell). Targets are resting limits: they fill at the price when the bar
# trades through them.


def test_entry_partial_target_then_final_target_net_of_charges():
    bars = [bar(0, 99, 101, 98, 100), bar(1, 101, 111, 100, 109), bar(2, 109, 116, 108, 115)]
    r = simulate(inp(), bars, R)
    assert r.status == "closed" and r.entry_price == D("100.10")
    assert [e[1] for e in r.events] == ["entry", "target", "target"]
    assert r.gross_pnl == 50 * (D(110) - D("100.10")) + 50 * (D(115) - D("100.10"))
    assert r.net_pnl is not None and r.net_pnl < r.gross_pnl  # charges deducted
    assert r.r_multiple == r.net_pnl / D(500)


def test_stop_counts_first_when_both_hit_same_bar():
    bars = [bar(0, 99, 101, 98, 100), bar(1, 100, 112, 94, 105)]
    r = simulate(inp(), bars, R)
    assert r.status == "stopped" and r.exit_reason == "stop"
    assert r.gross_pnl == (D("94.90") - D("100.10")) * 100


def test_gap_through_stop_fills_at_open_and_gap_entry_fills_worse():
    bars = [bar(0, 102, 103, 101, 102), bar(1, 90, 92, 89, 91)]
    r = simulate(inp(), bars, R)
    assert r.entry_price == D("102.10")  # gapped above stop-entry -> open 102 (+7 bps, tick up)
    assert r.events[-1][2] == D("89.90")  # gapped below stop -> open 90 (-7 bps, tick down)


def test_expiry_when_entry_not_hit():
    bars = [bar(i, 97, 98, 96, 97) for i in range(5)]
    r = simulate(inp(), bars, R)
    assert r.status == "expired" and r.net_pnl is None


def test_invalidation_and_time_stop():
    bars = [bar(0, 99, 101, 98, 100), bar(1, 99, 100, 95.5, 96)]
    r = simulate(inp(invalidation_rule="CLOSE_BELOW(97)"), bars, R)
    assert r.status == "invalidated" and r.events[-1][2] == D("95.90")  # close 96 - 7 bps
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


def test_target_touched_but_not_traded_through_does_not_fill():
    # Resting limit: a bar whose high only touches the target does not fill it (no queue optimism).
    bars = [bar(0, 99, 101, 98, 100), bar(1, 101, 110, 100, 109)]
    r = simulate(inp(targets=((D(110), 100),)), bars, R)
    assert r.status == "open" and [e[1] for e in r.events] == ["entry"]


def test_larger_impact_estimate_wins_over_class_default():
    bars = [bar(0, 99, 101, 98, 100), bar(1, 100, 112, 94, 105)]
    r = simulate(inp(impact_cost_pct=D("0.5")), bars, R)  # 50 bps > 7 bps default
    assert r.entry_price == D("100.50")
    assert r.events[-1][2] == D("94.50")  # 95 x (1 - 0.005) = 94.525 -> tick down


def test_result_records_simulator_and_rules_versions():
    from retcom_market.sim import SIM_VERSION

    r = simulate(inp(), [bar(0, 99, 101, 98, 100)], R)
    assert r.sim_version == SIM_VERSION and r.rules_version == R.sim.version


def test_each_leg_uses_the_rules_of_its_own_date():
    # Futures: entry before 1 Apr 2026 (STT 0.02%), exit after (0.05%): STT is a sell-side charge,
    # so only the exit-date rate applies; a short's entry is the sell and uses the earlier rate.
    t0 = datetime(2026, 3, 30, 4, 0, tzinfo=UTC)
    bars = [
        Bar(t0, D(100), D(101), D(99), D(100), 10),
        Bar(t0 + timedelta(days=3), D(100), D(100), D(85), D(86), 10),
    ]
    p = inp(
        side="sell",
        segment=Segment.FUTURES,
        created_at=t0,
        valid_until=t0 + timedelta(days=5),
        entry=D(100),
        stop=D(110),
        targets=((D(90), 100),),
        invalidation_rule="",
    )
    r = simulate(p, bars, R)
    assert r.status == "closed" and r.charges is not None
    sell_value = r.entry_price * 100  # type: ignore[operator]
    assert D(r.charges["stt"]) == (sell_value * D("0.0002")).quantize(D("0.01"))


def test_open_trade_is_marked_like_a_close_exit_at_the_last_bar():
    bars = [bar(0, 99, 101, 97.5, 98)]  # buy stop 100 fills at 100.10, bar closes at 98
    still_open = simulate(inp(), bars, R)
    closed = simulate(inp(invalidation_rule="CLOSE_BELOW(99)"), bars, R)  # exits at that close
    assert still_open.status == "open" and closed.status == "invalidated"
    assert still_open.mark_price == D(98) and still_open.mark_at == bars[0].ts
    # one execution model: the mark is exactly what closing there would have produced
    assert still_open.mark_pnl == closed.net_pnl
    assert (
        still_open.mark_pnl is not None and still_open.mark_pnl < (D("97.90") - D("100.10")) * 100
    )
    assert closed.mark_pnl is None and closed.mark_price is None

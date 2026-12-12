"""Optional volume participation cap in the bar simulator (Milestone E). Without a cap every
result must equal the legacy result exactly; with one, fills are bounded by bar volume."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from retcom_market.advisor.costs import Segment
from retcom_market.advisor.indicators import Bar
from retcom_market.advisor.paper import LiquidityCap, PaperInput, simulate
from retcom_market.advisor.rules import default_rules

D = Decimal
R = default_rules()
T0 = datetime(2026, 12, 7, 4, 0, tzinfo=UTC)


def bar(i: int, o: int, h: int, lo: int, c: int, vol: int = 1000) -> Bar:
    return Bar(T0 + timedelta(days=i), D(o), D(h), D(lo), D(c), vol)


def inp(**over: object) -> PaperInput:
    base: dict[str, object] = dict(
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
    return PaperInput(**base)  # type: ignore[arg-type]


def cap(x: str, **kw: object) -> LiquidityCap:
    return LiquidityCap(D(x), **kw)  # type: ignore[arg-type]


PATHS = {
    "targets": [bar(0, 99, 101, 98, 100), bar(1, 101, 111, 100, 109), bar(2, 109, 116, 108, 115)],
    "stop": [bar(0, 99, 101, 98, 100), bar(1, 100, 112, 94, 105)],
    "expiry": [bar(i, 90, 95, 89, 92) for i in range(5)],
}


@pytest.mark.parametrize("name", sorted(PATHS))
def test_a_loose_cap_changes_nothing(name: str) -> None:
    legacy = simulate(inp(), PATHS[name], R)
    loose = simulate(inp(liquidity=cap("1")), PATHS[name], R)  # 1000 volume >= 100 qty
    for f in ("status", "entry_price", "exit_value", "net_pnl", "r_multiple", "events"):
        assert getattr(loose, f) == getattr(legacy, f), f
    assert legacy.liquidity == {} and legacy.qty_filled in (0, 100)


def test_partial_entry_fills_what_the_bar_allows_and_r_uses_the_filled_quantity() -> None:
    bars = [bar(0, 99, 101, 98, 100, vol=600), *PATHS["targets"][1:]]
    r = simulate(inp(liquidity=cap("0.05")), bars, R)  # 5% of 600 = 30
    assert r.qty_filled == 30 and r.events[0] == (bars[0].ts, "entry", D("100.10"), 30)
    assert r.liquidity["entry_capped"] == 1
    assert r.r_multiple is not None and r.net_pnl is not None
    assert r.r_multiple == r.net_pnl / (D(5) * 30)
    assert sum(q for _t, k, _p, q in r.events if k == "target" and q) == 30


def test_reject_policy_skips_a_trade_the_bar_cannot_fill() -> None:
    bars = [bar(0, 99, 101, 98, 100, vol=600), *PATHS["targets"][1:]]
    r = simulate(inp(liquidity=cap("0.05", on_short="reject")), bars, R)
    assert r.status == "expired" and r.exit_reason == "volume_cap" and r.entry_at is None
    assert r.liquidity["rejected"] == 1


def test_zero_volume_bar_fills_nothing_and_the_entry_waits() -> None:
    bars = [bar(0, 99, 101, 98, 100, vol=0), bar(1, 99, 101, 98, 100), bar(2, 101, 116, 100, 115)]
    r = simulate(inp(liquidity=cap("1")), bars, R)
    assert r.entry_at == bars[1].ts and r.liquidity["zero_volume_bars"] == 1


def test_a_capped_stop_exits_over_several_bars() -> None:
    bars = [
        bar(0, 99, 101, 98, 100, vol=10_000),  # entry: 4% of 10000 = 400 >= 100
        bar(1, 100, 101, 94, 96, vol=1000),  # stop: 4% of 1000 = 40
        bar(2, 95, 96, 93, 94, vol=1000),  # 40 more (gap below: fills at the open)
        bar(3, 94, 95, 92, 93, vol=1000),  # last 20
    ]
    r = simulate(inp(liquidity=cap("0.04"), invalidation_rule=""), bars, R)
    stops = [(t, q) for t, k, _p, q in r.events if k == "stop"]
    assert [q for _t, q in stops] == [40, 40, 20] and r.status == "stopped"
    assert r.liquidity == {"exit_capped": 2} and r.qty_filled == 100


def test_forced_exits_are_never_capped_but_counted() -> None:
    bars = [bar(0, 99, 101, 98, 100), bar(1, 100, 101, 96, 97, vol=100)]  # 5% of 100 = 5
    r = simulate(inp(liquidity=cap("0.05"), holding_days_max=1, invalidation_rule=""), bars, R)
    assert r.exit_reason == "time_stop" and r.qty_open == 0
    assert r.liquidity["forced_over_cap"] == 1


def test_unknown_volume_is_rejected_or_ignored_by_policy() -> None:
    p = inp(liquidity=cap("0.01"), volume_known=False)
    r = simulate(p, PATHS["targets"], R)
    assert r.status == "expired" and r.exit_reason == "volume_unknown"
    ign = simulate(replace(p, liquidity=cap("0.01", missing_volume="ignore")), PATHS["targets"], R)
    assert ign.status == "closed" and ign.qty_filled == 100
    assert ign.liquidity == {"volume_unknown": 1}


def test_the_cap_must_be_a_share_of_volume() -> None:
    for bad in ("0", "-0.1", "1.5"):
        with pytest.raises(ValueError):
            cap(bad)

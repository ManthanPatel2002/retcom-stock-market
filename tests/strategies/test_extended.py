"""Extra backtest metrics on hand-made trades."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

import pytest

from retcom_market.advisor.indicators import Bar
from retcom_market.strategies.engine import TradeRecord
from retcom_market.strategies.extended import extended, loss_streak, sortino

START, END = date(2024, 1, 1), date(2024, 12, 31)


def bars_until(end: date, n: int, f: Callable[[int], float]) -> list[Bar]:
    days = [d for i in range(2 * n) if (d := end - timedelta(days=i)).weekday() < 5][:n]
    return [
        Bar(datetime.combine(d, time(4, 0), UTC), c, c + 1, c - 1, c, 1000)
        for i, d in enumerate(reversed(days))
        for c in [Decimal(str(round(f(i), 2)))]
    ]


def trade(day: date, r: str, held: int = 3) -> TradeRecord:
    at = datetime.combine(day, time(4, 0), UTC)
    out, one = at + timedelta(days=held), Decimal(1)
    return TradeRecord("s", "X", day, "buy", at, out, "stop", one, one, Decimal(r),
                       Decimal(r) * 100, charges=Decimal("2.50"))  # fmt: skip


def test_known_values() -> None:
    days = [date(2024, 12, 2) + timedelta(days=7 * i) for i in range(4)]
    ts = [trade(d, r) for d, r in zip(days, ("2", "-1", "-1", "1"), strict=True)]
    index = bars_until(END, 500, lambda i: 100 + i)
    x = extended(ts, index, START, END)
    assert (x["wins"], x["losses"], x["max_losing_streak"]) == (2, 2, 2)
    assert x["reward_risk"] == 1.5 and x["charges_inr_fixed_units"] == "10.00"
    assert x["avg_holding_days"] == 3.0
    assert x["sortino_per_trade"] == pytest.approx(0.25 / (0.5**0.5), abs=1e-4)
    assert x["regimes"]["up"]["trades"] == 4 and x["regimes"]["up"]["win_rate"] == 0.5
    assert x["benchmark"]["return_pct"] > 0 and x["benchmark"]["max_drawdown_pct"] == 0
    assert 0 < x["exposure_pct"] < 10 and x["recovery_factor"] is not None


def test_regime_uses_only_bars_known_on_the_signal_day() -> None:
    day = date(2024, 7, 1)
    up_then_crash = bars_until(END, 500, lambda i: 100 + i if i < 372 else 60)
    same_until = bars_until(END, 500, lambda i: 100.0 + i)
    a = extended([trade(day, "1")], up_then_crash, START, END)["regimes"]
    assert a == extended([trade(day, "1")], same_until, START, END)["regimes"]


def test_no_trades_and_no_losses_stay_empty_not_zero() -> None:
    x = extended([], [], START, END)
    assert x["sharpe_annual"] is None and x["avg_holding_days"] is None and x["benchmark"] is None
    y = extended([trade(START, "1"), trade(START, "2")], [], START, END)
    assert y["sortino_annual"] is None and y["recovery_factor"] is None
    assert loss_streak([]) == 0 and sortino([1.0]) is None

"""Price levels from bars, with no look-ahead (knowledge/05-technical-analysis/
support-resistance-trend-volume.md, stop-loss-and-targets.md).

- Fractal swing high at i: high[i] is the max of high[i-k .. i+k]; it is only known once bar i+k has
  closed, so the last k bars can never be swing points.
- Structure stop (long): nearest confirmed swing low below the close, minus max(buffer × ATR, 1
  tick).
- ATR stop (long): close - m × ATR.
Prices are rounded to the tick: stops down, resistance up (conservative)."""

from __future__ import annotations

from collections.abc import Sequence
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal

from retcom_market.advisor.indicators import Bar


def to_tick(x: Decimal, tick: Decimal, *, up: bool) -> Decimal:
    q = (x / tick).to_integral_value(rounding=ROUND_CEILING if up else ROUND_FLOOR)
    return (q * tick).quantize(tick)


def swing_points(bars: Sequence[Bar], k: int) -> tuple[list[int], list[int]]:
    """Indexes of confirmed fractal swing highs and lows."""
    if k < 1:
        raise ValueError("k must be >= 1")
    highs: list[int] = []
    lows: list[int] = []
    for i in range(k, len(bars) - k):
        win = bars[i - k : i + k + 1]
        if bars[i].high == max(b.high for b in win):
            highs.append(i)
        if bars[i].low == min(b.low for b in win):
            lows.append(i)
    return highs, lows


def nearest_support(bars: Sequence[Bar], k: int, lookback: int) -> Decimal | None:
    """Highest confirmed swing low below the last close, within ``lookback`` bars."""
    close = bars[-1].close
    start = max(0, len(bars) - lookback)
    _, lows = swing_points(bars, k)
    below = [bars[i].low for i in lows if i >= start and bars[i].low < close]
    return max(below) if below else None


def nearest_resistance(bars: Sequence[Bar], k: int, lookback: int) -> Decimal | None:
    """Lowest confirmed swing high above the last close, within ``lookback`` bars."""
    close = bars[-1].close
    start = max(0, len(bars) - lookback)
    highs, _ = swing_points(bars, k)
    above = [bars[i].high for i in highs if i >= start and bars[i].high > close]
    return min(above) if above else None


def structure_stop(support: Decimal, atr: Decimal, buffer_atr: Decimal, tick: Decimal) -> Decimal:
    return to_tick(support - max(buffer_atr * atr, tick), tick, up=False)


def atr_stop(close: Decimal, atr: Decimal, mult: Decimal, tick: Decimal) -> Decimal:
    return to_tick(close - mult * atr, tick, up=False)


def r_targets(entry: Decimal, stop: Decimal, rs: Sequence[Decimal], tick: Decimal) -> list[Decimal]:
    """Long targets at entry + r × (entry - stop). Empty when the stop is not below the entry."""
    risk = entry - stop
    if risk <= 0:
        return []
    return [to_tick(entry + r * risk, tick, up=False) for r in rs]

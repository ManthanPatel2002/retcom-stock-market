"""Indicators on Decimal OHLCV bars, per knowledge/05-technical-analysis/ formulas.

All functions return a list aligned with the input (``None`` until enough bars exist).
RSI, ATR and ADX use Wilder smoothing (alpha = 1/n), EMA uses alpha = 2/(n+1).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

Series = list[Decimal | None]
ZERO = Decimal(0)


@dataclass(frozen=True)
class Bar:
    ts: datetime  # UTC, bar start
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int

    def __post_init__(self) -> None:
        if self.ts.tzinfo is None:
            raise ValueError("bar timestamp must be timezone-aware")
        if min(self.open, self.high, self.low, self.close) <= 0:
            raise ValueError("prices must be > 0")
        if not (self.low <= min(self.open, self.close) and self.high >= max(self.open, self.close)):
            raise ValueError("inconsistent OHLC")
        if self.volume < 0:
            raise ValueError("volume must be >= 0")


def _check(n: int) -> None:
    if n < 1:
        raise ValueError("period must be >= 1")


def sma(values: Sequence[Decimal], n: int) -> Series:
    _check(n)
    out: Series = [None] * len(values)
    window = ZERO
    for i, v in enumerate(values):
        window += v
        if i >= n:
            window -= values[i - n]
        if i >= n - 1:
            out[i] = window / n
    return out


def ema(values: Sequence[Decimal], n: int) -> Series:
    """EMA seeded with the SMA of the first n values."""
    _check(n)
    out: Series = [None] * len(values)
    if len(values) < n:
        return out
    k = Decimal(2) / (n + 1)
    prev = sum(values[:n], ZERO) / n
    out[n - 1] = prev
    for i in range(n, len(values)):
        prev = values[i] * k + prev * (1 - k)
        out[i] = prev
    return out


def _wilder(values: Sequence[Decimal], n: int, start: int) -> Series:
    """Wilder smoothing: seed = mean of the first n values from ``start``, then (prev*(n-1)+x)/n."""
    out: Series = [None] * len(values)
    if len(values) < start + n:
        return out
    prev = sum(values[start : start + n], ZERO) / n
    out[start + n - 1] = prev
    for i in range(start + n, len(values)):
        prev = (prev * (n - 1) + values[i]) / n
        out[i] = prev
    return out


def rsi(closes: Sequence[Decimal], n: int = 14) -> Series:
    _check(n)
    gains = [ZERO] + [max(closes[i] - closes[i - 1], ZERO) for i in range(1, len(closes))]
    losses = [ZERO] + [max(closes[i - 1] - closes[i], ZERO) for i in range(1, len(closes))]
    ag, al = _wilder(gains, n, 1), _wilder(losses, n, 1)
    out: Series = [None] * len(closes)
    for i, (g, lo) in enumerate(zip(ag, al, strict=True)):
        if g is None or lo is None:
            continue
        if lo == 0:
            out[i] = Decimal(100) if g > 0 else Decimal(50)
        else:
            out[i] = Decimal(100) - Decimal(100) / (1 + g / lo)
    return out


def true_range(bars: Sequence[Bar]) -> list[Decimal]:
    out: list[Decimal] = []
    for i, b in enumerate(bars):
        if i == 0:
            out.append(b.high - b.low)
        else:
            pc = bars[i - 1].close
            out.append(max(b.high - b.low, abs(b.high - pc), abs(b.low - pc)))
    return out


def atr(bars: Sequence[Bar], n: int = 14) -> Series:
    _check(n)
    return _wilder(true_range(bars), n, 0)


def macd(
    closes: Sequence[Decimal], fast: int = 12, slow: int = 26, signal: int = 9
) -> tuple[Series, Series]:
    f, s = ema(closes, fast), ema(closes, slow)
    line: Series = [
        a - b if a is not None and b is not None else None for a, b in zip(f, s, strict=True)
    ]
    first = next((i for i, v in enumerate(line) if v is not None), None)
    sig: Series = [None] * len(closes)
    if first is not None:
        vals = [v for v in line[first:] if v is not None]
        for j, v in enumerate(ema(vals, signal)):
            sig[first + j] = v
    return line, sig


def adx(bars: Sequence[Bar], n: int = 14) -> Series:
    _check(n)
    plus = [ZERO]
    minus = [ZERO]
    for i in range(1, len(bars)):
        up = bars[i].high - bars[i - 1].high
        down = bars[i - 1].low - bars[i].low
        plus.append(up if up > down and up > 0 else ZERO)
        minus.append(down if down > up and down > 0 else ZERO)
    tr = true_range(bars)
    str_, sp, sm = _wilder(tr, n, 1), _wilder(plus, n, 1), _wilder(minus, n, 1)
    dx: list[Decimal] = []
    idx: list[int] = []
    for i in range(len(bars)):
        t, p, m = str_[i], sp[i], sm[i]
        if t is None or p is None or m is None or t == 0:
            continue
        pdi, mdi = 100 * p / t, 100 * m / t
        dx.append(ZERO if pdi + mdi == 0 else 100 * abs(pdi - mdi) / (pdi + mdi))
        idx.append(i)
    out: Series = [None] * len(bars)
    for j, v in enumerate(_wilder(dx, n, 0)):
        if v is not None:
            out[idx[j]] = v
    return out


def bollinger(
    closes: Sequence[Decimal], n: int = 20, k: Decimal = Decimal(2)
) -> tuple[Series, Series, Series]:
    """Bollinger Bands (knowledge 05-technical-analysis/indicators-volatility-volume.md):
    middle = SMA(n); sigma = population standard deviation (ddof 0) of the last n closes;
    upper/lower = middle ± k·sigma. Returns (middle, upper, lower)."""
    _check(n)
    mid = sma(closes, n)
    up: Series = [None] * len(closes)
    lo: Series = [None] * len(closes)
    for i, m in enumerate(mid):
        if m is None:
            continue
        var = sum(((c - m) ** 2 for c in closes[i - n + 1 : i + 1]), ZERO) / n
        sd = var.sqrt()
        up[i], lo[i] = m + k * sd, m - k * sd
    return mid, up, lo


def vwap(bars: Sequence[Bar]) -> Series:
    """Session VWAP using typical price; pass one session's bars."""
    out: Series = []
    pv, vol = ZERO, 0
    for b in bars:
        pv += (b.high + b.low + b.close) / 3 * b.volume
        vol += b.volume
        out.append(pv / vol if vol else None)
    return out


def highest(values: Sequence[Decimal], n: int) -> Series:
    _check(n)
    return [max(values[i - n + 1 : i + 1]) if i >= n - 1 else None for i in range(len(values))]


def lowest(values: Sequence[Decimal], n: int) -> Series:
    _check(n)
    return [min(values[i - n + 1 : i + 1]) if i >= n - 1 else None for i in range(len(values))]


def pct_change(values: Sequence[Decimal], n: int) -> Series:
    _check(n)
    return [
        (values[i] / values[i - n] - 1) * 100 if i >= n and values[i - n] != 0 else None
        for i in range(len(values))
    ]

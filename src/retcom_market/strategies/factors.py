"""Shared, look-ahead-safe building blocks for the 5 templates.

Fundamental score (0-100) and red flags come from the one fundamentals engine
(``retcom_market.fundamentals``, profile ``factor_v1``): one point-in-time annual row plus the
price *on the day*, so valuation is never taken from today.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from zoneinfo import ZoneInfo

from retcom_market import fundamentals as fe
from retcom_market.advisor import indicators as ind
from retcom_market.advisor.indicators import Bar

D = Decimal
IST = ZoneInfo("Asia/Kolkata")
ZERO = D(0)
PROFILE = "factor_v1"


def red_flags(row: Mapping[str, Any]) -> list[str]:
    """Blocking red flags of the authoritative profile (factor_v1) for one point-in-time row:
    the raised ones, plus ``UNCHECKED:<flag>`` for a flag whose input is absent. Fail closed:
    a gap never lets a stock pass a gate a real value could have failed (Milestone C, FD-3)."""
    raised, unchecked = fe.red_flags(row, PROFILE)
    return [*raised, *(f"UNCHECKED:{f}" for f in unchecked)]


def fundamental_score(row: Mapping[str, Any], price: Decimal) -> int:
    """0-100 from the fundamentals engine (profile factor_v1): quality (ROCE, margin), cash
    conversion, balance sheet, 1-year growth, earnings yield at ``price`` (the day's close)."""
    return fe.total(row, PROFILE, price=price)


def passes_fundamentals(
    fundamentals: Mapping[str, Mapping[str, Any]], sym: str, price: Decimal, min_score: Decimal
) -> tuple[bool, str]:
    row = fundamentals.get(sym)
    if row is None:
        return False, "no filed fundamentals yet"
    flags = red_flags(row)
    if flags:
        return False, "red flags: " + ",".join(flags)
    s = fundamental_score(row, price)
    if s < min_score:
        return False, f"fundamental score {s} < {min_score}"
    return True, f"fundamental score {s}/100 (FY ending {row.get('period_end')})"


def memo[T](bars: Sequence[Bar], key: str, fn: Callable[[], T]) -> T:
    """``fn()``, remembered on the engine's read-only view of one stock up to one day
    (``engine.Upto``). A walk-forward asks for the same indicator once per parameter set. Only for
    values that depend on nothing but ``bars`` and what ``key`` names."""
    cache: dict[str, Any] | None = getattr(bars, "memo", None)
    if cache is None:  # a plain list (live scans, tests)
        return fn()
    if key not in cache:
        cache[key] = fn()
    out: T = cache[key]
    return out


def closes(bars: Sequence[Bar]) -> list[Decimal]:
    return [b.close for b in bars]


def last(series: ind.Series) -> Decimal | None:
    return series[-1] if series else None


def sma_last(bars: Sequence[Bar], n: int) -> Decimal | None:
    if len(bars) < n:
        return None
    return memo(bars, f"sma{n}", lambda: sum((b.close for b in bars[-n:]), ZERO) / n)


def atr_last(bars: Sequence[Bar], n: int = 14) -> Decimal | None:
    if len(bars) < n + 1:
        return None
    return memo(bars, f"atr{n}", lambda: last(ind.atr(bars[-(n * 3 + 1) :], n)))


def momentum_12_1(bars: Sequence[Bar]) -> Decimal | None:
    """Return from 252 to 21 trading days ago (skips the last month: short-term reversal)."""
    if len(bars) < 253:
        return None
    a, b = bars[-253].close, bars[-22].close
    return (b / a - 1) * 100 if a > 0 else None


def avg_volume(bars: Sequence[Bar], n: int = 20) -> Decimal:
    xs = bars[-n:]
    return D(sum(b.volume for b in xs)) / len(xs) if xs else ZERO


def turnover_cr(bars: Sequence[Bar], n: int = 20) -> Decimal:
    def value() -> Decimal:
        xs = bars[-n:]
        if not xs:
            return ZERO
        return sum((b.close * b.volume for b in xs), ZERO) / len(xs) / D(10_000_000)

    return memo(bars, f"turnover{n}", value)


def nifty_uptrend(index: Mapping[str, Sequence[Bar]], n: int = 50) -> bool:
    nb = index.get("NIFTY", ())
    s = sma_last(nb, n)
    return bool(nb) and s is not None and nb[-1].close > s


def ist_day(b: Bar) -> date:
    return b.ts.astimezone(IST).date()


def tick(x: Decimal) -> Decimal:
    """Round to the NSE 0.05 tick."""
    return (x / D("0.05")).quantize(D(1), rounding=ROUND_HALF_UP) * D("0.05")

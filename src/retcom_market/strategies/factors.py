"""Shared, look-ahead-safe building blocks for the 5 templates.

Fundamental score (0-100) mirrors the advisor scorecard pillars (knowledge
03-fundamental-analysis/key-ratios.md, earnings-quality-red-flags.md) but works on one
point-in-time annual row plus the price *on the day*, so valuation is never taken from today.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from zoneinfo import ZoneInfo

from retcom_market.advisor import indicators as ind
from retcom_market.advisor.indicators import Bar

D = Decimal
IST = ZoneInfo("Asia/Kolkata")
ZERO = D(0)


def _d(row: Mapping[str, Any], k: str) -> Decimal | None:
    v = row.get(k)
    return None if v is None else D(str(v))


def _band(x: Decimal | None, cuts: Sequence[Decimal]) -> int:
    """0..len(cuts): how many cut-offs x reaches."""
    return 0 if x is None else sum(1 for c in cuts if x >= c)


def red_flags(row: Mapping[str, Any]) -> list[str]:
    pat, cfo = _d(row, "pat_cr"), _d(row, "cfo_cr")
    ebit, interest = _d(row, "ebit_cr"), _d(row, "interest_cr")
    flags = []
    if pat is not None and pat <= 0:
        flags.append("LOSS_MAKING")
    if pat and pat > 0 and cfo is not None and cfo / pat < D("0.5"):
        flags.append("CFO_PAT_LT_0_5")
    if interest and interest > 0 and ebit is not None and ebit / interest < D("1.5"):
        flags.append("INTEREST_COVER_LT_1_5")
    return flags


def fundamental_score(row: Mapping[str, Any], price: Decimal) -> int:
    """0-100: quality (ROCE, margin), cash conversion, balance sheet, growth, earnings yield.

    Each of the 5 pillars scores 0-4 (cut-offs below), total scaled to 100.
    """
    rev, ebit, pat = _d(row, "revenue_cr"), _d(row, "ebit_cr"), _d(row, "pat_cr")
    cfo, eq, debt = _d(row, "cfo_cr"), _d(row, "equity_cr"), _d(row, "total_debt_cr") or ZERO
    shares, prev = _d(row, "shares_cr"), _d(row, "revenue_prev_cr")
    cap = (eq or ZERO) + debt
    roce = ebit / cap * 100 if ebit is not None and cap > 0 else None
    margin = ebit / rev * 100 if ebit is not None and rev else None
    cash = cfo / pat if cfo is not None and pat and pat > 0 else None
    de = debt / eq if eq and eq > 0 else None
    growth = (rev / prev - 1) * 100 if rev is not None and prev and prev > 0 else None
    ey = pat / shares / price * 100 if pat is not None and shares and price > 0 else None
    pts = (
        (_band(roce, (D(10), D(15), D(20), D(25))) + _band(margin, (D(8), D(12), D(18), D(25))))
        // 2
        + _band(cash, (D("0.6"), D("0.8"), D(1), D("1.2")))
        + _balance(debt, de)
        + _band(growth, (D(0), D(8), D(15), D(25)))
        + _band(ey, (D(2), D(3), D(5), D(7)))
    )
    return int(pts * 100 // 20)


def _balance(debt: Decimal, de: Decimal | None) -> int:
    if debt == 0:
        return 4
    if de is None:
        return 0
    return 4 - _band(de, (D("0.3"), D("0.7"), D("1.2"), D(2)))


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


def closes(bars: Sequence[Bar]) -> list[Decimal]:
    return [b.close for b in bars]


def last(series: ind.Series) -> Decimal | None:
    return series[-1] if series else None


def sma_last(bars: Sequence[Bar], n: int) -> Decimal | None:
    if len(bars) < n:
        return None
    return sum((b.close for b in bars[-n:]), ZERO) / n


def atr_last(bars: Sequence[Bar], n: int = 14) -> Decimal | None:
    if len(bars) < n + 1:
        return None
    return last(ind.atr(bars[-(n * 3 + 1) :], n))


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
    xs = bars[-n:]
    if not xs:
        return ZERO
    return sum((b.close * b.volume for b in xs), ZERO) / len(xs) / D(10_000_000)


def nifty_uptrend(index: Mapping[str, Sequence[Bar]], n: int = 50) -> bool:
    nb = index.get("NIFTY", ())
    s = sma_last(nb, n)
    return bool(nb) and s is not None and nb[-1].close > s


def ist_day(b: Bar) -> date:
    return b.ts.astimezone(IST).date()


def tick(x: Decimal) -> Decimal:
    """Round to the NSE 0.05 tick."""
    return (x / D("0.05")).quantize(D(1), rounding=ROUND_HALF_UP) * D("0.05")

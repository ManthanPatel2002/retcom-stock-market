"""FROZEN copies of the two fundamental scorers as they were before Milestone B (git 0a7d234,
src/retcom_market/advisor/fundamentals.py and strategies/factors.py). Test oracle only: the
engine adapters must give exactly these results. Do not edit, do not import from src.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

D = Decimal
ZERO = D(0)


@dataclass(frozen=True)
class Scorecard:
    symbol: str
    as_of_period: date
    stale: bool
    scores: dict[str, int]
    total: int
    red_flags: tuple[str, ...]
    ratios: dict[str, str]


def _card_band(x: Decimal | None, cuts: tuple[Decimal, ...]) -> int:
    if x is None:
        return 0
    return sum(1 for c in cuts if x >= c)


def _cagr(now: Decimal, then: Decimal, years: int = 3) -> Decimal | None:
    if then <= 0 or now <= 0:
        return None
    growth: Decimal = (now / then) ** (Decimal(1) / years)
    return (growth - 1) * 100


def scorecard(f: Any, today: date) -> Scorecard:
    cap_emp = f.equity_cr + f.total_debt_cr
    roce = f.ebit_cr / cap_emp * 100 if cap_emp > 0 else None
    margin = f.ebit_cr / f.revenue_cr * 100 if f.revenue_cr > 0 else None
    de = f.total_debt_cr / f.equity_cr if f.equity_cr > 0 else None
    icov = f.ebit_cr / f.interest_cr if f.interest_cr > 0 else None
    cfo_pat = f.cfo_cr / f.pat_cr if f.pat_cr > 0 else None
    eps = f.pat_cr / f.shares_cr
    pe = f.price / eps if eps > 0 else None
    sales_cagr = _cagr(f.revenue_cr, f.revenue_3y_ago_cr)
    eps_cagr = _cagr(eps, f.eps_3y_ago)
    D = Decimal
    scores = {
        "quality": min(
            5,
            (
                _card_band(roce, (D(8), D(12), D(15), D(20), D(25)))
                + _card_band(margin, (D(5), D(10), D(15), D(20), D(25)))
            )
            // 2,
        ),
        "growth": min(
            5,
            (
                _card_band(sales_cagr, (D(0), D(5), D(10), D(15), D(20)))
                + _card_band(eps_cagr, (D(0), D(5), D(10), D(15), D(20)))
            )
            // 2,
        ),
        "valuation": 0 if pe is None else 5 - _card_band(pe, (D(15), D(25), D(35), D(50), D(80))),
        "balance_sheet": 5
        if f.total_debt_cr == 0
        else (0 if de is None else 5 - _card_band(de, (D("0.3"), D("0.6"), D(1), D("1.5"), D(2)))),
        "cash_conversion": _card_band(cfo_pat, (D("0.5"), D("0.7"), D("0.85"), D(1), D("1.2"))),
    }
    flags = []
    if f.pledge_pct > 25:
        flags.append("PLEDGE_GT_25PCT")
    if f.auditor_qualified:
        flags.append("AUDITOR_QUALIFIED")
    if cfo_pat is not None and cfo_pat < D("0.5"):
        flags.append("CFO_PAT_LT_0_5")
    if icov is not None and icov < D("1.5"):
        flags.append("INTEREST_COVER_LT_1_5")
    if f.pat_cr <= 0:
        flags.append("LOSS_MAKING")

    def s(x: Decimal | None) -> str:
        return "n/a" if x is None else str(x.quantize(D("0.01")))

    return Scorecard(
        f.symbol,
        f.period_end,
        stale=(today - f.period_end).days > 200,  # > 2 quarters old
        scores=scores,
        total=sum(scores.values()),
        red_flags=tuple(flags),
        ratios={
            "roce_pct": s(roce),
            "ebit_margin_pct": s(margin),
            "debt_equity": s(de),
            "interest_cover": s(icov),
            "cfo_pat": s(cfo_pat),
            "pe": s(pe),
            "sales_cagr_3y_pct": s(sales_cagr),
            "eps_cagr_3y_pct": s(eps_cagr),
        },
    )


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

"""Fundamental scorecard (skill fundamental-scorecard; knowledge/03-fundamental-analysis/key-
ratios.md,
valuation-methods.md, earnings-quality-red-flags.md). Inputs: manual CSV rows (FundamentalRow).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from retcom_market.advisor.data.manual_import import FundamentalRow

ZERO = Decimal(0)


@dataclass(frozen=True)
class Scorecard:
    symbol: str
    as_of_period: date
    stale: bool
    scores: dict[str, int]  # 0-5 per pillar
    total: int  # 0-25
    red_flags: tuple[str, ...]
    ratios: dict[str, str]


def _band(x: Decimal | None, cuts: tuple[Decimal, Decimal, Decimal, Decimal, Decimal]) -> int:
    if x is None:
        return 0
    return sum(1 for c in cuts if x >= c)


def _cagr(now: Decimal, then: Decimal, years: int = 3) -> Decimal | None:
    if then <= 0 or now <= 0:
        return None
    growth: Decimal = (now / then) ** (Decimal(1) / years)
    return (growth - 1) * 100


def scorecard(f: FundamentalRow, today: date) -> Scorecard:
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
                _band(roce, (D(8), D(12), D(15), D(20), D(25)))
                + _band(margin, (D(5), D(10), D(15), D(20), D(25)))
            )
            // 2,
        ),
        "growth": min(
            5,
            (
                _band(sales_cagr, (D(0), D(5), D(10), D(15), D(20)))
                + _band(eps_cagr, (D(0), D(5), D(10), D(15), D(20)))
            )
            // 2,
        ),
        "valuation": 0 if pe is None else 5 - _band(pe, (D(15), D(25), D(35), D(50), D(80))),
        "balance_sheet": 5
        if f.total_debt_cr == 0
        else (0 if de is None else 5 - _band(de, (D("0.3"), D("0.6"), D(1), D("1.5"), D(2)))),
        "cash_conversion": _band(cfo_pat, (D("0.5"), D("0.7"), D("0.85"), D(1), D("1.2"))),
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

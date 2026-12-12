"""Advisor scorecard (0-25): an adapter over the one fundamentals engine.

The formulas, cut-offs and red flags live in ``retcom_market.fundamentals`` (profile
``scorecard_v1``, deprecated for new uses: new code uses ``factor_v1``). This module keeps the old
``Scorecard`` shape for the ``advisor fundamentals`` CLI, the legacy long-term scan and the
consensus red-flag check; tests/fundamentals prove the results are unchanged.
Inputs: manual CSV or Yahoo import rows (FundamentalRow). Not point-in-time: never use it in a
historical simulation.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from retcom_market import fundamentals as fe
from retcom_market.advisor.data.manual_import import FundamentalRow

PROFILE = "scorecard_v1"
RATIOS = (
    "roce_pct",
    "ebit_margin_pct",
    "debt_equity",
    "interest_cover",
    "cfo_pat",
    "pe",
    "sales_cagr_3y_pct",
    "eps_cagr_3y_pct",
)


@dataclass(frozen=True)
class Scorecard:
    symbol: str
    as_of_period: date
    stale: bool
    scores: dict[str, int]  # 0-5 per pillar
    total: int  # 0-25
    red_flags: tuple[str, ...]
    ratios: dict[str, str]


def _fmt(x: Decimal | None) -> str:
    return "n/a" if x is None else str(x.quantize(Decimal("0.01")))


def scorecard(f: FundamentalRow, today: date) -> Scorecard:
    row = f.model_dump()
    r = fe.score(row, PROFILE, today=today)
    m = fe.compute(row, f.price).values  # interest cover is shown, not scored
    return Scorecard(
        f.symbol,
        f.period_end,
        stale=bool(r.stale),
        scores=dict(r.pillars),
        total=r.total,
        red_flags=r.red_flags,
        ratios={k: _fmt(m[k]) for k in RATIOS},
    )

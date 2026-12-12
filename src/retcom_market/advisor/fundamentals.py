"""Advisor scorecard (0-25): an adapter over the one fundamentals engine.

The formulas, cut-offs and red flags live in ``retcom_market.fundamentals`` (profile
``scorecard_v1``, deprecated for new uses: new code uses ``factor_v1``). This module keeps the old
``Scorecard`` shape for the ``advisor fundamentals`` CLI, the legacy long-term scan and the
consensus red-flag check; tests/fundamentals prove the results are unchanged.
Inputs: manual CSV or Yahoo import rows (FundamentalRow) and the row's input status (fields the
source did not report: they are read as absent, never as the neutral value stored in the row).
Not point-in-time: never use it in a historical simulation.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from retcom_market import fundamentals as fe
from retcom_market.advisor.data.manual_import import FundamentalRow

PROFILE = "scorecard_v1"
# An unchecked flag blocks when its input is a company-specific gap (the financial flags, the
# same set factor_v1 gates on). Pledge and auditor opinion are never in the Yahoo feed: they are
# reported as unknown, not blocking (docs/FUNDAMENTALS.md §"Missing values").
BLOCK_IF_UNCHECKED = frozenset(fe.profile("factor_v1").red_flags)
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
    unchecked_flags: tuple[str, ...] = ()
    complete: bool = True
    input_status: dict[str, str] = field(default_factory=dict)

    @property
    def blocking_flags(self) -> tuple[str, ...]:
        """Raised flags plus ``UNCHECKED:<flag>`` for unchecked financial flags (fail closed)."""
        gaps = tuple(f"UNCHECKED:{f}" for f in self.unchecked_flags if f in BLOCK_IF_UNCHECKED)
        return self.red_flags + gaps


def _fmt(x: Decimal | None) -> str:
    return "n/a" if x is None else str(x.quantize(Decimal("0.01")))


def scorecard(f: FundamentalRow, today: date, status: Mapping[str, str] | None = None) -> Scorecard:
    row = {**f.model_dump(), "field_status": dict(status or {})}
    r = fe.score(row, PROFILE, today=today)
    m = fe.compute(fe.usable(row), f.price).values  # interest cover is shown, not scored
    return Scorecard(
        f.symbol,
        f.period_end,
        stale=bool(r.stale),
        scores=dict(r.pillars),
        total=r.total,
        red_flags=r.red_flags,
        ratios={k: _fmt(m[k]) for k in RATIOS},
        unchecked_flags=r.unchecked_flags,
        complete=r.complete,
        input_status=r.input_status,
    )

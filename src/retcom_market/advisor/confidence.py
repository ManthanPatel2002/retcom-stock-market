"""Confidence score 0-100 (knowledge/20-recommendation-playbooks/recommendation-framework.md#4).

score = 40*evidence + 25*regime_fit + 20*confluence + 15*liquidity. Bands: high >= 70, medium 50-69,
low < 50 (not published). The score ranks ideas; it is NOT a probability of profit.
Confluence is weighted by learned agent weights (self-improvement loop, bounded 0.05-0.40).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from retcom_market.advisor.models import AgentVote, Bias, Side

ZERO, ONE = Decimal(0), Decimal(1)
DEFAULT_WEIGHT = Decimal("0.15")


@dataclass(frozen=True)
class Confidence:
    score: Decimal
    band: Literal["high", "medium", "low"]
    parts: dict[str, str]


def _clip(x: Decimal) -> Decimal:
    return max(ZERO, min(ONE, x))


def evidence(expectancy_r: Decimal | None, n_trades: int) -> Decimal:
    if expectancy_r is None or n_trades <= 0:
        return ZERO
    return _clip(expectancy_r / Decimal("0.3")) * min(ONE, Decimal(n_trades) / 100)


def confluence(votes: Sequence[AgentVote], side: Side, weights: Mapping[str, Decimal]) -> Decimal:
    """Weighted share of agents agreeing with the trade, scaled by their strength.

    Neutral votes count in the denominator (they don't confirm); opposing votes count as zero.
    """
    want = Bias.BULL if side is Side.BUY else Bias.BEAR
    total = agree = ZERO
    for v in votes:
        w = weights.get(v.agent, DEFAULT_WEIGHT)
        total += w
        if v.bias is want:
            agree += w * v.strength
    return agree / total if total > 0 else ZERO


def liquidity(impact_cost_pct: Decimal) -> Decimal:
    if impact_cost_pct < Decimal("0.05"):
        return ONE
    if impact_cost_pct < Decimal("0.25"):
        return Decimal("0.5")
    return ZERO


def score(
    *,
    expectancy_r: Decimal | None,
    n_trades: int,
    regime_fit: Decimal,
    votes: Sequence[AgentVote],
    side: Side,
    weights: Mapping[str, Decimal],
    impact_cost_pct: Decimal,
) -> Confidence:
    if regime_fit not in (ZERO, Decimal("0.5"), ONE):
        raise ValueError("regime_fit must be 0, 0.5 or 1")
    e = evidence(expectancy_r, n_trades)
    c = confluence(votes, side, weights)
    liq = liquidity(impact_cost_pct)
    s = 40 * e + 25 * regime_fit + 20 * c + 15 * liq
    band: Literal["high", "medium", "low"] = "high" if s >= 70 else "medium" if s >= 50 else "low"
    parts = {
        "evidence": str(e),
        "regime_fit": str(regime_fit),
        "confluence": str(c),
        "liquidity": str(liq),
    }
    return Confidence(s.quantize(Decimal("0.1")), band, parts)

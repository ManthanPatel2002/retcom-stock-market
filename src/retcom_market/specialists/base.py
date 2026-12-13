"""What each chat specialist can do, built from the agent registry (``agents/registry.py``) plus the
data each adapter needs. Used by the router and by ``GET /api/v1/advisor/agents``."""

from __future__ import annotations

from dataclasses import dataclass

from retcom_market.agents.registry import AGENTS
from retcom_market.specialists.contract import SPECIALIST_IDS, SpecialistId

NEEDS: dict[SpecialistId, tuple[str, ...]] = {
    "fundamental-trader": ("annual fundamentals (point in time)", "decision-day price"),
    "technical-trader": ("daily bars (>= 60; 221 for trend)", "index bars (optional)"),
    "news-trader": ("company news items", "economic / event calendar"),
    "fundtech-trader": ("fundamental-trader result", "technical-trader result"),
    "option-trader": ("option-chain snapshot", "ATM IV history (optional)"),
}
NOTES: dict[SpecialistId, str] = {
    "fundamental-trader": "factor_v1 score and red flags; no quarterly trend scoring",
    "technical-trader": "indicators, trend, swing levels and stop candidates; no intraday bars",
    "news-trader": "lists news and event risk; no sentiment, so never directional",
    "fundtech-trader": "F+T template thresholds; reports disagreement",
    "option-trader": "needs a stored chain; history is not collected yet (insufficient_data)",
}


@dataclass(frozen=True)
class Capability:
    id: SpecialistId
    name: str
    horizons: tuple[str, ...]
    instrument: str
    needs: tuple[str, ...]
    knowledge: tuple[str, ...]
    note: str


def capabilities() -> tuple[Capability, ...]:
    out = []
    for sid in SPECIALIST_IDS:
        spec = AGENTS[sid]
        out.append(
            Capability(
                id=sid,
                name=spec.name,
                horizons=tuple(spec.horizons),
                instrument=spec.instrument or "equity",
                needs=NEEDS[sid],
                knowledge=tuple(spec.knowledge),
                note=NOTES[sid],
            )
        )
    return tuple(out)

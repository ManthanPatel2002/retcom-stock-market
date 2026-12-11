"""Strategy ownership: which agent owns which REGISTRY strategy, in which horizon (ARCHITECTURE §5).

Every strategy belongs to exactly one trader agent and one horizon. Horizon and instrument kind
derive from the engine ``style`` so there is one place that says how a strategy behaves.
"""

from __future__ import annotations

from dataclasses import dataclass

from retcom_market.agents.registry import (
    AGENTS,
    ENGINE_STYLE,
    TRADERS,
    Horizon,
    InstrumentKind,
    canonical,
)
from retcom_market.strategies.base import Strategy
from retcom_market.strategies.templates import REGISTRY


@dataclass(frozen=True)
class StrategyMeta:
    strategy_id: str
    agent: str
    horizon: Horizon
    instrument: InstrumentKind
    timeframe: str


def meta(s: Strategy) -> StrategyMeta:
    horizon, kind = ENGINE_STYLE[s.style]
    return StrategyMeta(s.id, s.agent, horizon, kind, s.timeframe)


def meta_for(strategy_id: str) -> StrategyMeta | None:
    s = REGISTRY.get(strategy_id)
    return meta(s) if s else None


def agent_for(strategy_id: str) -> str | None:
    """Owner agent of a strategy id (REGISTRY only; legacy advisor setups map in LEGACY)."""
    m = meta_for(strategy_id)
    if m:
        return m.agent
    return LEGACY.get(strategy_id)


def strategies_of(agent: str, horizon: str | None = None) -> list[Strategy]:
    a = canonical(agent)
    return [
        s
        for s in REGISTRY.values()
        if s.agent == a and (horizon is None or ENGINE_STYLE[s.style][0] == horizon)
    ]


def check_ownership() -> list[str]:
    """Problems with the REGISTRY ownership rules; empty list = valid."""
    problems: list[str] = []
    for s in REGISTRY.values():
        if s.agent not in TRADERS:
            problems.append(f"{s.id}: owner {s.agent!r} is not a trader agent")
            continue
        horizon, kind = ENGINE_STYLE[s.style]
        spec = AGENTS[s.agent]
        if horizon not in spec.horizons or kind != spec.instrument:
            problems.append(f"{s.id}: {spec.name} does not trade {kind} {horizon}")
    return problems


# Recommendations made by the old advisor scanner (advisor/scan.py setups) before they were
# ported into REGISTRY. Used only to attribute old rows to an agent.
LEGACY: dict[str, str] = {
    "swing_s1_pullback": "technical-trader",
    "swing_s2_breakout": "technical-trader",
    "swing": "technical-trader",
    "lt_p3_quality": "fundamental-trader",
}

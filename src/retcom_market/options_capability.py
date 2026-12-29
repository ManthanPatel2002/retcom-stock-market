"""What the platform can and cannot do with options (Milestone E, docs/OPTIONS_CAPABILITY.md).

Every option backtest records this table in its manifest, so a result is never read as more
than its data allows. Levels:

- ``supported``: real data or exact rules, tested;
- ``partially_supported``: real data with a known, disclosed gap;
- ``synthetic``: computed from a model or a rule, not from market records;
- ``research_only``: usable to explore an idea, never as evidence for approval;
- ``unsupported``: not available; never faked (no fabricated option-chain history).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

CAPABILITY_VERSION = "options-capability.v2"
Level = Literal["supported", "partially_supported", "synthetic", "research_only", "unsupported"]


@dataclass(frozen=True)
class Capability:
    id: str
    level: Level
    detail: str
    where: str


CAPABILITIES: tuple[Capability, ...] = (
    Capability(
        "live_chain_snapshot",
        "partially_supported",
        "nearest expiry from the instrument master; quotes (bid/ask, OI, volume) and IV from "
        "SmartAPI; no previous-day OI, so change-of-OI analytics are skipped",
        "advisor/data/angel_options.py",
    ),
    Capability(
        "chain_analytics",
        "partially_supported",
        "PCR on OI, max pain, OI walls, liquidity filter, debit spreads; PCR on change of OI "
        "needs previous-day OI (unavailable)",
        "advisor/options.py",
    ),
    Capability(
        "pricing_model",
        "supported",
        "Black-76 / Black-Scholes prices, greeks and implied volatility (unit tested)",
        "sim/pricing.py",
    ),
    Capability(
        "paper_option_simulation",
        "supported",
        "paper fills, margin, payoff and expiry settlement in the simulator (no real orders)",
        "sim/engine.py, sim/margin.py, sim/settlement.py",
    ),
    Capability(
        "historical_option_chain",
        "partially_supported",
        "own full-chain snapshots every minute since 2026-12-29 (NIFTY, BANKNIFTY); before that "
        "unofficial 1-minute prices and OI of expired contracts from May 2021, checked against "
        "our index minutes, without bid/ask; NSE daily files only when downloaded by hand",
        "md/recorder.py, md/optionhist.py, md/optioncheck.py, md/fobhav.py",
    ),
    Capability(
        "backtest_option_prices",
        "synthetic",
        "Black-Scholes on the index path, IV from India VIX plus a smile proxy, a fixed "
        "half-spread per leg; real premiums, skew and liquidity are not known",
        "strategies/synth.py",
    ),
    Capability(
        "backtest_real_option_prices",
        "partially_supported",
        "second test on real 1-minute premiums; spread and lot sizes are still assumptions, and "
        "it never passes or fails a gate",
        "strategies/realopt.py",
    ),
    Capability(
        "backtest_option_results",
        "research_only",
        "results rest on synthetic prices: an idea filter, not evidence for approval",
        "strategies/synth.py, strategies/evaluate.py",
    ),
    Capability(
        "historical_expiry_calendar",
        "synthetic",
        "weekly expiry by weekday rule (Thursday, Tuesday from 2025-09-01); exchange holiday "
        "shifts and calendar changes before that are not modelled",
        "strategies/synth.weekly_expiry",
    ),
    Capability(
        "historical_lot_sizes",
        "unsupported",
        "lot sizes come from today's instrument master (a default when missing); past lot "
        "sizes are not stored",
        "strategies/synth.DEFAULT_LOT",
    ),
    Capability(
        "historical_fo_universe",
        "unsupported",
        "which stocks had F&O on a past date is not stored (survivorship: "
        "docs/BACKTEST_BIAS_AUDIT.md); a point-in-time universe file can be supplied",
        "strategies/universe.py",
    ),
    Capability(
        "stock_option_backtest",
        "unsupported",
        "the synthetic path has strike steps for indices only",
        "strategies/synth.STRIKE_STEP",
    ),
    Capability(
        "option_volume_cap",
        "unsupported",
        "the index path has no option volume: with a volume cap, option trades are rejected "
        "or counted as volume unknown (advisor/paper.LiquidityCap)",
        "strategies/engine._fill",
    ),
)


def table() -> dict[str, Any]:
    return {
        "version": CAPABILITY_VERSION,
        "capabilities": {
            c.id: {"level": c.level, "detail": c.detail, "where": c.where} for c in CAPABILITIES
        },
    }


def level(cap_id: str) -> Level:
    for c in CAPABILITIES:
        if c.id == cap_id:
            return c.level
    raise KeyError(cap_id)

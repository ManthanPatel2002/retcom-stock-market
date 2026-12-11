"""Single source of truth for the multi-agent advisor (docs/agents/ARCHITECTURE.md §1, §4).

Agents, their styles (= horizons), their skills and the knowledge files they cite live here. The
Claude Code files in ``claude/agents`` and ``claude/skills`` must match this module (checked by
``tests/agents/test_registry_files.py``); the backend API serves it read-only.

Old analyst ids (``technical-analyst`` …) stay readable through ``ALIASES`` so past rows in
``advisor.agent_views`` / ``agent_reports`` keep their meaning without a data rewrite.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Horizon = Literal["intraday", "swing", "long_term"]
InstrumentKind = Literal["equity", "option"]
Role = Literal["leader", "trader", "support"]
SkillGroup = Literal["global", "leader", "run", "support", "agent"]

HORIZONS: tuple[Horizon, ...] = ("intraday", "swing", "long_term")

# Engine style (strategies.base.Style) -> (agent horizon, instrument kind).
ENGINE_STYLE: dict[str, tuple[Horizon, InstrumentKind]] = {
    "intraday": ("intraday", "equity"),
    "swing": ("swing", "equity"),
    "long_term": ("long_term", "equity"),
    "options_intraday": ("intraday", "option"),
    "options_weekly": ("swing", "option"),
}

# Recommendation timeframe (advisor.models.Timeframe) -> agent horizon.
TIMEFRAME_HORIZON: dict[str, Horizon] = {
    "intraday": "intraday",
    "swing": "swing",
    "long_term": "long_term",
    "weekly_expiry": "swing",
}

K = "stock-market/knowledge/"


@dataclass(frozen=True)
class AgentSpec:
    id: str
    name: str
    role: Role
    model: Literal["opus", "sonnet"]
    horizons: tuple[Horizon, ...]
    instrument: InstrumentKind | None
    skills: tuple[str, ...]
    knowledge: tuple[str, ...]
    about: str
    color: str


@dataclass(frozen=True)
class SkillSpec:
    id: str
    group: SkillGroup
    version: int
    summary: str
    knowledge: tuple[str, ...]


# ── skills ───────────────────────────────────────────────────────────────────────────────────────
_SKILLS: tuple[SkillSpec, ...] = (
    # global: every trader may use them
    SkillSpec(
        "news-check",
        "global",
        2,
        "Event mode and high-impact news before any idea.",
        (
            K + "news/NEWS-CHECK-WORKFLOW.md",
            K + "news/economic-calendar.md",
            K + "news/news-impact-playbook.md",
        ),
    ),
    SkillSpec(
        "regime-check",
        "global",
        1,
        "Market regime (trend, volatility, breadth, macro) and allowed styles.",
        (K + "20-recommendation-playbooks/recommendation-framework.md",),
    ),
    SkillSpec(
        "risk-sizing",
        "global",
        2,
        "Size a candidate, check every limit and the agent budget; veto on failure.",
        (
            K + "05-technical-analysis/risk-management-position-sizing.md",
            K + "16-risk-and-portfolio/risk-of-ruin-and-drawdown-control.md",
        ),
    ),
    SkillSpec(
        "data-access",
        "global",
        1,
        "Which CLI gives which data, freshness rules and missing-data handling.",
        (
            K + "20-recommendation-playbooks/data-inputs-catalogue.md",
            K + "19-events/corporate-action-adjustments.md",
            K + "02-official-sources/trading-hours-and-sessions.md",
        ),
    ),
    SkillSpec(
        "trade-candidate",
        "global",
        1,
        "The structured candidate and view an agent hands to the leader.",
        (K + "20-recommendation-playbooks/recommendation-framework.md",),
    ),
    SkillSpec(
        "backtest-run",
        "global",
        1,
        "Walk-forward backtests on fixed splits, gates, and reading the report honestly.",
        (
            K + "17-quant/robustness-testing.md",
            K + "17-quant/strategy-evaluation-metrics.md",
            K + "05-technical-analysis/evidence-and-backtesting.md",
        ),
    ),
    SkillSpec(
        "strategy-lifecycle",
        "global",
        1,
        "Hypothesis -> rules -> new version -> backtest -> paper -> approval or rollback.",
        (
            K + "17-quant/strategy-evaluation-metrics.md",
            K + "17-quant/robustness-testing.md",
            K + "24-algo-trading/execution-and-backtest-infrastructure.md",
        ),
    ),
    SkillSpec(
        "daily-review",
        "global",
        2,
        "Grade outcomes per agent, style and strategy; propose evidence-based changes.",
        (K + "17-quant/strategy-evaluation-metrics.md", K + "17-quant/robustness-testing.md"),
    ),
    # leader
    SkillSpec(
        "recommendation-report",
        "leader",
        2,
        "Run report: market view, consensus table, per-agent section, vetoes, open positions.",
        (K + "20-recommendation-playbooks/recommendation-framework.md",),
    ),
    SkillSpec(
        "consensus",
        "leader",
        1,
        "Weighted agent votes, correlation discount, thresholds, routing; never a majority vote.",
        (
            K + "20-recommendation-playbooks/recommendation-framework.md",
            K + "17-quant/factor-investing-india.md",
        ),
    ),
    SkillSpec(
        "capital-allocation",
        "leader",
        1,
        "Paper capital and risk budget per agent from out-of-sample paper results.",
        (
            K + "16-risk-and-portfolio/portfolio-allocation.md",
            K + "16-risk-and-portfolio/risk-of-ruin-and-drawdown-control.md",
        ),
    ),
    # run commands (leader)
    *(
        SkillSpec(
            f"advisor-{r}",
            "run",
            2,
            f"Run the {r} flow.",
            (K + "20-recommendation-playbooks/recommendation-framework.md",),
        )
        for r in ("premarket", "intraday", "eod", "weekly", "review")
    ),
    SkillSpec(
        "advisor-status",
        "run",
        1,
        "Data health, drawdown state and open paper trades.",
        (K + "20-recommendation-playbooks/recommendation-framework.md",),
    ),
    # support
    SkillSpec(
        "global-cues",
        "support",
        1,
        "Overnight global markets -> India open bias.",
        (K + "10-global-markets/global-factors-india.md",),
    ),
    SkillSpec(
        "commodity-fx-check",
        "support",
        1,
        "Crude, metals, USD/INR, yields -> sector effects.",
        (
            K + "11-commodities/commodity-market-linkages.md",
            K + "13-economics-macro/macro-sector-impact-matrix.md",
        ),
    ),
    SkillSpec(
        "flow-analysis",
        "support",
        1,
        "FII/DII, participant OI, deals, insider activity.",
        (K + "18-market-microstructure/block-bulk-and-special-windows.md",),
    ),
    # agent-owned
    SkillSpec(
        "technical-scan",
        "agent",
        2,
        "Run the agent's technical strategies and review their candidates.",
        (
            K + "20-recommendation-playbooks/swing-positional-playbook.md",
            K + "20-recommendation-playbooks/intraday-playbook.md",
            K + "05-technical-analysis/multi-timeframe-analysis.md",
            K + "05-technical-analysis/stop-loss-and-targets.md",
        ),
    ),
    SkillSpec(
        "fundamental-scorecard",
        "agent",
        1,
        "Quality, growth, valuation, balance sheet and governance red flags.",
        (
            K + "03-fundamental-analysis/key-ratios.md",
            K + "03-fundamental-analysis/valuation-methods.md",
            K + "03-fundamental-analysis/earnings-quality-red-flags.md",
        ),
    ),
    SkillSpec(
        "options-chain-analysis",
        "agent",
        2,
        "OI build-up, PCR, IV rank, max pain, liquidity; defined-risk structures only.",
        (
            K + "14-derivatives/oi-and-option-chain-analysis.md",
            K + "14-derivatives/implied-volatility.md",
            K + "20-recommendation-playbooks/options-playbook.md",
        ),
    ),
    SkillSpec(
        "event-impact",
        "agent",
        1,
        "Classify an event, check source and priced-in, estimate impact horizon.",
        (
            K + "news/news-impact-playbook.md",
            K + "news/sources-india.md",
            K + "19-events/event-calendar.md",
        ),
    ),
    SkillSpec(
        "news-strategy",
        "agent",
        1,
        "News Trader strategies per horizon and how to improve them.",
        (K + "news/news-impact-playbook.md", K + "19-events/results-season-playbook.md"),
    ),
    SkillSpec(
        "results-day-setup",
        "agent",
        1,
        "Results-day surprise setups (Fundamental intraday and swing).",
        (
            K + "19-events/results-season-playbook.md",
            K + "03-fundamental-analysis/quarterly-results.md",
        ),
    ),
    SkillSpec(
        "fundamental-strategy",
        "agent",
        1,
        "Fundamental Trader strategies per horizon and how to improve them.",
        (
            K + "20-recommendation-playbooks/long-term-investing-playbook.md",
            K + "03-fundamental-analysis/valuation-methods.md",
        ),
    ),
    SkillSpec(
        "technical-strategy",
        "agent",
        1,
        "Technical Trader strategies per horizon and how to improve them.",
        (
            K + "05-technical-analysis/trading-setups.md",
            K + "05-technical-analysis/indicator-failure-cases.md",
        ),
    ),
    SkillSpec(
        "confluence-setup",
        "agent",
        1,
        "Fundamental shortlist + technical timing with thresholds fixed in advance.",
        (
            K + "17-quant/factor-investing-india.md",
            K + "20-recommendation-playbooks/swing-positional-playbook.md",
        ),
    ),
    SkillSpec(
        "option-strike-selection",
        "agent",
        1,
        "Pick strikes by premium, liquidity (spread, OI) and max loss.",
        (
            K + "14-derivatives/option-greeks-in-depth.md",
            K + "14-derivatives/oi-and-option-chain-analysis.md",
            K + "02-official-sources/fo-rules.md",
        ),
    ),
    SkillSpec(
        "option-strategy",
        "agent",
        1,
        "Option Trader strategies (intraday, swing) and how to improve them.",
        (
            K + "14-derivatives/option-strategy-selection-and-risk.md",
            K + "20-recommendation-playbooks/options-playbook.md",
        ),
    ),
)
SKILLS: dict[str, SkillSpec] = {s.id: s for s in _SKILLS}
GLOBAL_SKILLS: tuple[str, ...] = tuple(s.id for s in _SKILLS if s.group == "global")

# ── agents ───────────────────────────────────────────────────────────────────────────────────────
_ALL3: tuple[Horizon, ...] = HORIZONS
_AGENTS: tuple[AgentSpec, ...] = (
    AgentSpec(
        "financial-advisor",
        "Financial Advisor",
        "leader",
        "opus",
        (),
        None,
        ("news-check", "regime-check", "consensus", "capital-allocation", "recommendation-report"),
        (
            K + "20-recommendation-playbooks/recommendation-framework.md",
            K + "16-risk-and-portfolio/portfolio-allocation.md",
        ),
        "Leader: sets the plan, starts the traders, weighs their votes and makes the final call.",
        "#9B6BFF",
    ),
    AgentSpec(
        "news-trader",
        "News Trader",
        "trader",
        "sonnet",
        _ALL3,
        "equity",
        ("news-check", "event-impact", "news-strategy"),
        (
            K + "news/NEWS-CHECK-WORKFLOW.md",
            K + "news/news-impact-playbook.md",
            K + "19-events/results-season-playbook.md",
        ),
        "Trades verified news, filings and results; checks source and priced-in; a headline "
        "alone is never enough.",
        "#FFB86B",
    ),
    AgentSpec(
        "fundamental-trader",
        "Fundamental Trader",
        "trader",
        "sonnet",
        _ALL3,
        "equity",
        ("fundamental-scorecard", "results-day-setup", "fundamental-strategy"),
        (
            K + "03-fundamental-analysis/screening-checklist.md",
            K + "20-recommendation-playbooks/long-term-investing-playbook.md",
            K + "19-events/results-season-playbook.md",
        ),
        "Business quality and valuation; keeps a good company and a good trade at today's "
        "price apart.",
        "#6FE8B4",
    ),
    AgentSpec(
        "technical-trader",
        "Technical Trader",
        "trader",
        "sonnet",
        _ALL3,
        "equity",
        ("technical-scan", "technical-strategy"),
        (
            K + "20-recommendation-playbooks/swing-positional-playbook.md",
            K + "20-recommendation-playbooks/intraday-playbook.md",
            K + "05-technical-analysis/trading-setups.md",
        ),
        "Price, volume and volatility; indicators count only if they add value after costs.",
        "#C4A6FF",
    ),
    AgentSpec(
        "fundtech-trader",
        "Fundamental + Technical",
        "trader",
        "sonnet",
        _ALL3,
        "equity",
        ("fundamental-scorecard", "technical-scan", "confluence-setup"),
        (
            K + "17-quant/factor-investing-india.md",
            K + "20-recommendation-playbooks/swing-positional-playbook.md",
            K + "20-recommendation-playbooks/long-term-investing-playbook.md",
        ),
        "Confluence: sound businesses, timed with technicals, only past thresholds set in advance.",
        "#E3D6FF",
    ),
    AgentSpec(
        "option-trader",
        "Option Trader",
        "trader",
        "sonnet",
        ("intraday", "swing"),
        "option",
        ("options-chain-analysis", "option-strike-selection", "option-strategy"),
        (
            K + "20-recommendation-playbooks/options-playbook.md",
            K + "14-derivatives/option-strategy-selection-and-risk.md",
            K + "02-official-sources/fo-rules.md",
        ),
        "Index and stock options chosen by premium, liquidity and max loss; defined risk only, "
        "never naked selling.",
        "#FF3D6E",
    ),
    AgentSpec(
        "global-markets",
        "Global markets",
        "support",
        "sonnet",
        (),
        None,
        ("global-cues",),
        (K + "10-global-markets/global-factors-india.md",),
        "Support: overnight global cues for the shared market context.",
        "#9CC8FF",
    ),
    AgentSpec(
        "commodity-fx",
        "Commodities & FX",
        "support",
        "sonnet",
        (),
        None,
        ("commodity-fx-check",),
        (K + "10-global-markets/global-factors-india.md",),
        "Support: crude, metals, rupee and yields for the shared market context.",
        "#9CC8FF",
    ),
    AgentSpec(
        "money-flows",
        "Money flows",
        "support",
        "sonnet",
        (),
        None,
        ("flow-analysis",),
        (K + "18-market-microstructure/block-bulk-and-special-windows.md",),
        "Support: FII/DII, participant OI, deals and insider activity.",
        "#9CC8FF",
    ),
    AgentSpec(
        "risk-manager",
        "Risk manager",
        "support",
        "sonnet",
        (),
        None,
        ("risk-sizing",),
        (
            K + "05-technical-analysis/risk-management-position-sizing.md",
            K + "16-risk-and-portfolio/trade-management.md",
        ),
        "Support with veto over every agent; the engine veto can never be overridden.",
        "#FF9FB4",
    ),
    AgentSpec(
        "performance-reviewer",
        "Performance reviewer",
        "support",
        "opus",
        (),
        None,
        ("daily-review", "backtest-run", "strategy-lifecycle"),
        (K + "17-quant/strategy-evaluation-metrics.md", K + "17-quant/robustness-testing.md"),
        "Support: grades every outcome per agent and style; drafts improvement proposals.",
        "#9CC8FF",
    ),
)
AGENTS: dict[str, AgentSpec] = {a.id: a for a in _AGENTS}
TRADERS: tuple[str, ...] = tuple(a.id for a in _AGENTS if a.role == "trader")
LEADER = "financial-advisor"

ALIASES: dict[str, str] = {
    "news-events": "news-trader",
    "fundamental-analyst": "fundamental-trader",
    "technical-analyst": "technical-trader",
    "options-analyst": "option-trader",
}

# Pairs whose votes share features: their combined weight is discounted (ARCHITECTURE §2.3).
CORRELATED: tuple[tuple[str, str], ...] = (
    ("technical-trader", "fundtech-trader"),
    ("news-trader", "fundamental-trader"),
)


def canonical(agent: str) -> str:
    """Current id for an agent id (old analyst names map to their trader)."""
    return ALIASES.get(agent, agent)


def is_trader(agent: str) -> bool:
    return canonical(agent) in TRADERS


def covers(agent: str, horizon: str, instrument: str) -> bool:
    """True when the trader trades this horizon and instrument kind."""
    a = AGENTS.get(canonical(agent))
    return bool(a and a.role == "trader" and horizon in a.horizons and a.instrument == instrument)


def skills_of(agent: str) -> tuple[str, ...]:
    """Own skills plus, for traders, every global skill."""
    a = AGENTS[canonical(agent)]
    own = a.skills
    if a.role != "trader":
        return own
    return own + tuple(s for s in GLOBAL_SKILLS if s not in own)

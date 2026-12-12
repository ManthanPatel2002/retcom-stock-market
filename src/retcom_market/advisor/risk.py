"""Risk engine: position sizing and hard limits with veto reason codes.

Rules: knowledge/05-technical-analysis/risk-management-position-sizing.md (sections 1, 3, 4),
knowledge/16-risk-and-portfolio/risk-of-ruin-and-drawdown-control.md#3,
knowledge/20-recommendation-playbooks/recommendation-framework.md#3 (validation).
Pure functions: the caller supplies portfolio state. A veto here cannot be overridden by any agent.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_FLOOR, Decimal
from importlib import resources
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from retcom_market.advisor.costs import Segment, round_trip
from retcom_market.advisor.models import Candidate, Side, Timeframe
from retcom_market.advisor.rules import Rules

PctCfg = Annotated[Decimal, Field(gt=0, le=100)]


class RiskConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    capital_inr: Annotated[Decimal, Field(gt=0)]
    risk_per_trade_pct: Annotated[Decimal, Field(gt=0, le=5)]
    max_open_risk_pct: PctCfg
    daily_loss_stop_pct: PctCfg
    intraday_daily_loss_stop_pct: PctCfg
    weekly_loss_half_size_pct: PctCfg
    sector_open_risk_pct: PctCfg
    max_position_pct: PctCfg
    max_position_small_cap_pct: PctCfg
    consecutive_losses_cooloff: Annotated[int, Field(ge=1, le=50)]
    vix_half_size_above: Annotated[Decimal, Field(gt=0)]
    drawdown_half_size_pct: PctCfg
    drawdown_quarter_size_pct: PctCfg
    max_impact_cost_pct: PctCfg
    stop_min_atr: Annotated[Decimal, Field(gt=0)]
    stop_max_atr: Annotated[Decimal, Field(gt=0)]
    phase: Literal["paper", "small_live", "normal"]
    # an open trade's mark older than this counts as stopped out in the daily loss (fail closed)
    mark_max_age_hours: Annotated[int, Field(ge=1, le=168)] = 96
    # candidate market data (``as_of``) older than this is refused at submit (Milestone B)
    max_data_age_hours: dict[Timeframe, Annotated[int, Field(ge=1, le=168)]] = Field(
        default_factory=lambda: {
            Timeframe.INTRADAY: 2,
            Timeframe.SWING: 96,
            Timeframe.LONG_TERM: 96,
            Timeframe.WEEKLY_EXPIRY: 96,
        }
    )
    # a regime snapshot older than this is refused at submit; intraday also needs today's IST
    # session (Milestone C, P-7). Daily-bar regime: 8 h covers a pre-market snapshot to the close.
    max_regime_age_hours: dict[Timeframe, Annotated[int, Field(ge=1, le=168)]] = Field(
        default_factory=lambda: {
            Timeframe.INTRADAY: 8,
            Timeframe.SWING: 96,
            Timeframe.LONG_TERM: 96,
            Timeframe.WEEKLY_EXPIRY: 96,
        }
    )
    min_reward_risk: dict[Timeframe, Annotated[Decimal, Field(gt=0)]]


def load_risk_config(path: Path | None = None) -> RiskConfig:
    raw = (
        path.read_text(encoding="utf-8")
        if path
        else resources.files("retcom_market.advisor").joinpath("defaults/risk.toml").read_text()
    )
    return RiskConfig.model_validate(tomllib.loads(raw))


@dataclass(frozen=True)
class OpenRisk:
    symbol: str
    sector: str
    risk_inr: Decimal
    timeframe: Timeframe


@dataclass(frozen=True)
class PortfolioState:
    equity_inr: Decimal  # capital + realised net P&L
    peak_equity_inr: Decimal
    open_positions: tuple[OpenRisk, ...] = ()
    day_pnl_inr: Decimal = Decimal(0)  # realized net P&L of trades closed today (IST session)
    week_pnl_inr: Decimal = Decimal(0)
    consecutive_losses: int = 0
    india_vix: Decimal | None = None
    event_mode: Literal["normal", "caution", "no_new_trades"] = "normal"
    paused_strategies: frozenset[str] = frozenset()
    # open trades' loss if closed now, charges included (<= 0; see store._open_mtm_loss)
    open_mtm_loss_inr: Decimal = Decimal(0)

    @property
    def day_loss_basis_inr(self) -> Decimal:
        """What the daily loss stop compares: realized today + open MTM loss + costs."""
        return self.day_pnl_inr + self.open_mtm_loss_inr


@dataclass
class RiskDecision:
    verdict: Literal["approved", "reduced", "vetoed"]
    quantity: int = 0
    lots: int = 0
    risk_inr: Decimal = Decimal(0)
    risk_pct: Decimal = Decimal(0)
    size_multiplier: Decimal = Decimal(1)
    reward_risk: Decimal = Decimal(0)
    costs_inr: Decimal = Decimal(0)
    position_value_inr: Decimal = Decimal(0)
    reasons: list[str] = field(default_factory=list)


def size_multiplier(cfg: RiskConfig, st: PortfolioState) -> tuple[Decimal, list[str]]:
    """Drawdown, volatility, weekly-loss and event scaling (multiplicative)."""
    m, why = Decimal(1), []
    dd_pct = (
        (st.peak_equity_inr - st.equity_inr) / st.peak_equity_inr * 100
        if st.peak_equity_inr > 0
        else Decimal(0)
    )
    if dd_pct >= cfg.drawdown_quarter_size_pct:
        m *= Decimal("0.25")
        why.append("DD_QUARTER_SIZE")
    elif dd_pct >= cfg.drawdown_half_size_pct:
        m *= Decimal("0.5")
        why.append("DD_HALF_SIZE")
    if st.india_vix is not None and st.india_vix > cfg.vix_half_size_above:
        m *= Decimal("0.5")
        why.append("VIX_HALF_SIZE")
    if st.week_pnl_inr <= -cfg.weekly_loss_half_size_pct / 100 * st.equity_inr:
        m *= Decimal("0.5")
        why.append("WEEKLY_LOSS_HALF_SIZE")
    if st.event_mode == "caution":
        m *= Decimal("0.5")
        why.append("EVENT_CAUTION_HALF_SIZE")
    return m, why


def _segment_for_costs(c: Candidate) -> Segment:
    seg = c.instrument.segment
    if seg is Segment.DELIVERY and c.timeframe is Timeframe.INTRADAY:
        return Segment.INTRADAY
    return seg


def evaluate(
    c: Candidate, st: PortfolioState, cfg: RiskConfig, rules: Rules, *, today: date
) -> RiskDecision:
    d = RiskDecision(verdict="approved")
    veto: list[str] = []

    # Portfolio-level blocks (drawdown_control #3)
    dd_pct = (st.peak_equity_inr - st.equity_inr) / st.peak_equity_inr * 100
    if dd_pct >= cfg.drawdown_quarter_size_pct:
        veto.append("DD_PAUSE_REVIEW")
    stop_pct = (
        cfg.intraday_daily_loss_stop_pct
        if c.timeframe is Timeframe.INTRADAY
        else cfg.daily_loss_stop_pct
    )
    if st.day_loss_basis_inr <= -stop_pct / 100 * st.equity_inr:
        veto.append("DAILY_LOSS_STOP")
    if st.consecutive_losses >= cfg.consecutive_losses_cooloff:
        veto.append("CONSECUTIVE_LOSS_COOLOFF")
    if st.event_mode == "no_new_trades":
        veto.append("EVENT_NO_NEW_TRADES")
    if c.strategy_id in st.paused_strategies:
        veto.append("STRATEGY_PAUSED")

    # Candidate validity (framework #3)
    dist = abs(c.entry - c.stop_loss)
    if c.instrument.segment is not Segment.OPTIONS and not (
        cfg.stop_min_atr * c.atr <= dist <= cfg.stop_max_atr * c.atr
    ):
        veto.append("STOP_DISTANCE_OUT_OF_ATR_BAND")
    rr = c.reward_risk
    d.reward_risk = rr
    if rr < cfg.min_reward_risk[c.timeframe]:
        veto.append("REWARD_RISK_BELOW_MIN")
    if c.impact_cost_pct > cfg.max_impact_cost_pct:
        veto.append("ILLIQUID_IMPACT_COST")
    if (
        c.instrument.segment is Segment.OPTIONS
        and st.india_vix is not None
        and st.india_vix > cfg.vix_half_size_above
        and c.side is Side.SELL
        and c.max_loss_per_unit is None
    ):
        veto.append("NO_NAKED_SHORT_OPTIONS_IN_HIGH_VIX")

    # Sizing (fixed fractional, section 1/3)
    mult, why = size_multiplier(cfg, st)
    d.size_multiplier = mult
    d.reasons.extend(why)
    budget = st.equity_inr * cfg.risk_per_trade_pct / 100 * mult
    unit = c.instrument.lot_size
    seg = _segment_for_costs(c)

    def costs_for(qty: int) -> Decimal:
        entry_v, stop_v = c.entry * qty, c.stop_loss * qty
        buy_v, sell_v = (entry_v, stop_v) if c.side is Side.BUY else (stop_v, entry_v)
        return round_trip(rules, segment=seg, buy_value=buy_v, sell_value=sell_v, day=today).total

    # Budget covers loss to stop + round-trip costs (framework #3: risk_inr includes est. costs).
    risk_per_lot = c.risk_per_unit * unit
    lots = int((budget / risk_per_lot).to_integral_value(rounding=ROUND_FLOOR))
    for _ in range(
        20
    ):  # fixed point: shrink until loss-to-stop + costs fits (converges in 2-3 steps)
        if lots <= 0 or risk_per_lot * lots + costs_for(unit * lots) <= budget:
            break
        room = budget - costs_for(unit * lots)
        lots = min(lots - 1, int((room / risk_per_lot).to_integral_value(rounding=ROUND_FLOOR)))
    max_pos_pct = cfg.max_position_small_cap_pct if c.instrument.small_cap else cfg.max_position_pct
    if c.instrument.segment in (Segment.DELIVERY, Segment.INTRADAY):
        cap_lots = int(
            (st.equity_inr * max_pos_pct / 100 / (c.entry * unit)).to_integral_value(
                rounding=ROUND_FLOOR
            )
        )
        if cap_lots < lots:
            lots = cap_lots
            d.reasons.append("CAPPED_BY_MAX_POSITION")
    if lots < 1:
        veto.append("SIZE_BELOW_ONE_UNIT")
    qty = max(lots, 0) * unit
    costs = costs_for(qty) if qty else Decimal(0)
    value = c.entry * qty
    risk_inr = c.risk_per_unit * qty + costs

    # Portfolio heat and sector limits (section 4)
    open_total = sum((p.risk_inr for p in st.open_positions), Decimal(0))
    if open_total + risk_inr > cfg.max_open_risk_pct / 100 * st.equity_inr:
        veto.append("MAX_OPEN_RISK")
    sector_total = sum(
        (p.risk_inr for p in st.open_positions if p.sector == c.instrument.sector), Decimal(0)
    )
    if (
        c.instrument.sector != "unknown"
        and sector_total + risk_inr > cfg.sector_open_risk_pct / 100 * st.equity_inr
    ):
        veto.append("SECTOR_RISK")
    if any(p.symbol == c.instrument.symbol for p in st.open_positions):
        veto.append("ALREADY_OPEN_IN_SYMBOL")

    d.lots, d.quantity, d.costs_inr, d.position_value_inr = max(lots, 0), qty, costs, value
    d.risk_inr = risk_inr
    d.risk_pct = risk_inr / st.equity_inr * 100 if st.equity_inr > 0 else Decimal(0)
    if veto:
        d.verdict = "vetoed"
        d.reasons = veto + d.reasons
    elif mult < 1 or "CAPPED_BY_MAX_POSITION" in d.reasons:
        d.verdict = "reduced"
    return d

"""Entry plan for a long cash-equity idea (swing, long term; intraday only with a live quote).

Rules [Strategy] (knowledge/05-technical-analysis stop-loss-and-targets, risk-management-position-
sizing; 20-recommendation-playbooks/recommendation-framework §3):
- Needs a usable technical result with a bullish view; otherwise ``no_trade``.
- Entry zone: current price down to price - pullback_atr x ATR, never closer than
  min_stop_gap_atr x ATR to the stop.
- Stop: the structure stop (below the confirmed swing low) when its distance from the zone middle is
  inside risk.toml's ATR band, else the ATR stop. Levels come only from the technical calculations.
- Targets: R multiples from config (first = the horizon's minimum reward/risk).
- Short ideas are not planned (cash equity cannot be held short overnight in India)."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from retcom_market.advisor.models import Bias
from retcom_market.advisor.risk import RiskConfig, load_risk_config
from retcom_market.analysis import config as acfg
from retcom_market.analysis.common import fact, usable
from retcom_market.specialists.contract import SpecialistResult
from retcom_market.validation.calc import to_tick
from retcom_market.validation.models import QuoteIn, TradePlan

D = Decimal
DEFAULT_TICK = Decimal("0.05")


@dataclass
class EntryPlan:
    symbol: str
    horizon: str
    status: str  # "plan" | "no_trade"
    reasons: list[str] = field(default_factory=list)
    entry_low: Decimal | None = None
    entry_high: Decimal | None = None
    stop: Decimal | None = None
    stop_method: str | None = None
    targets: list[Decimal] = field(default_factory=list)
    target_r: list[Decimal] = field(default_factory=list)
    risk_per_share: Decimal | None = None
    atr: Decimal | None = None
    atr_pct: Decimal | None = None
    adv_inr: Decimal | None = None
    resistance: Decimal | None = None
    confirmation: list[str] = field(default_factory=list)
    invalidation: str = ""
    catalysts: list[str] = field(default_factory=list)
    downside: list[str] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)
    trade_plan: TradePlan | None = None


def _q(x: Decimal) -> Decimal:
    return x.quantize(D("0.01"), ROUND_HALF_UP)


def build(
    symbol: str,
    horizon: str,
    tech: SpecialistResult | None,
    quote: QuoteIn | None,
    news: SpecialistResult | None = None,
    *,
    tick: Decimal = DEFAULT_TICK,
    strategy_id: str | None = None,
    risk: RiskConfig | None = None,
    cfg: acfg.EntryCfg | None = None,
) -> EntryPlan:
    risk = risk or load_risk_config()
    cfg = cfg or acfg.get().entry
    out = EntryPlan(symbol=symbol, horizon=horizon, status="no_trade")
    if not usable(tech) or tech is None:
        out.reasons.append("No usable technical analysis for this symbol.")
        return out
    out.sources = list(tech.evidence_refs)
    atr, close = fact(tech, "atr14"), fact(tech, "close")
    out.atr, out.atr_pct, out.adv_inr = atr, fact(tech, "atr_pct"), fact(tech, "adv20_inr")
    out.resistance = fact(tech, "resistance")
    if tech.view is None or tech.view.bias is not Bias.BULL:
        bias = tech.view.bias.value if tech.view else "none"
        out.reasons.append(f"The technical rules do not show a long setup (view: {bias}).")
        return out
    if quote is None:
        out.reasons.append("No current price.")
        return out
    if horizon == "intraday" and not quote.live:
        out.reasons.append("Intraday plans need a live quote.")
        return out
    if atr is None or close is None:
        out.reasons.append("ATR or close missing in the technical result.")
        return out
    out.sources.append(quote.snapshot_id)
    price = quote.price
    stops = {lv.basis: lv.price for lv in tech.levels if lv.kind == "stop"}
    high = to_tick(price, tick)
    mid_guess = high - cfg.pullback_atr * atr / 2
    lo_band, hi_band = risk.stop_min_atr * atr, risk.stop_max_atr * atr
    stop, method = None, None
    s_struct = stops.get("stop_structure")
    if s_struct is not None and lo_band <= mid_guess - s_struct <= hi_band:
        stop, method = s_struct, "structure (below the confirmed swing low)"
    elif stops.get("stop_atr") is not None:
        stop, method = stops["stop_atr"], "ATR stop"
    if stop is None or stop >= price:
        out.reasons.append("No valid stop below the current price.")
        return out
    low = max(
        to_tick(price - cfg.pullback_atr * atr, tick),
        to_tick(stop + cfg.min_stop_gap_atr * atr, tick),
    )
    if low > high:
        out.reasons.append("Price is too close to the stop for an entry zone.")
        return out
    entry = to_tick((low + high) / 2, tick)
    risk_ps = entry - stop
    rs = cfg.target_r[horizon]
    targets = [to_tick(entry + r * risk_ps, tick) for r in rs]
    out.status = "plan"
    out.entry_low, out.entry_high, out.stop, out.stop_method = low, high, stop, method
    out.targets, out.target_r, out.risk_per_share = targets, list(rs), risk_ps
    out.confirmation = [
        f"Enter only inside {low}–{high}; skip if the price opens above {high}.",
        "Prefer a daily close above the 20-day EMA before adding.",
    ]
    out.invalidation = f"Daily close below {stop}."
    if out.resistance is not None and out.resistance < targets[0]:
        out.reasons.append(
            f"Resistance {out.resistance} sits below target 1 ({targets[0]}): partial exit there."
        )
    if news is not None:
        out.catalysts = [r for r in news.risks if r.startswith("High-impact event")][:5]
    out.downside = [
        f"Stop hit: about -1R = {_q(risk_ps)} per share before costs.",
        "A gap below the stop fills worse than the stop (loss larger than 1R).",
    ]
    if out.atr_pct is not None:
        out.downside.append(f"Daily ATR is {out.atr_pct}% of price: normal noise of that size.")
    out.trade_plan = TradePlan(
        symbol=symbol,
        horizon=horizon,  # type: ignore[arg-type]
        side="long",
        entry=entry,
        stop=stop,
        targets=tuple(targets),
        style="long_term_add" if horizon == "long_term" else "long_breakout",
        strategy_id=strategy_id,
        invalidation=out.invalidation[:300],
        snapshot_ids=tuple(dict.fromkeys(out.sources)),
    )
    return out

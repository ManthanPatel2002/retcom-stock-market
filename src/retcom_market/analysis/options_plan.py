"""Defined-risk options plan from the options specialist's debit spreads.

Only structures with a known max loss are considered (debit spreads from
``advisor.options.debit_spread``); naked option selling is never proposed. A structure qualifies
when its max loss per lot fits the budget (default: risk.toml risk_per_trade_pct of capital) and
both ATM legs passed the liquidity filter. Otherwise the answer is ``no_trade``."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_FLOOR, Decimal

from retcom_market.advisor.risk import RiskConfig, load_risk_config
from retcom_market.analysis.common import usable
from retcom_market.specialists.contract import SpecialistResult


@dataclass
class Structure:
    kind: str
    legs: str
    max_loss_per_lot: Decimal
    max_profit_per_lot: Decimal | None
    breakeven: Decimal | None
    lots: int
    total_max_loss: Decimal


@dataclass
class OptionsPlan:
    underlying: str
    status: str  # "plan" | "no_trade"
    budget_inr: Decimal
    structures: list[Structure] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)


def build(
    underlying: str,
    opt: SpecialistResult | None,
    *,
    capital_inr: Decimal,
    budget_inr: Decimal | None = None,
    fno_allowed: bool | None = None,
    risk: RiskConfig | None = None,
) -> OptionsPlan:
    risk = risk or load_risk_config()
    budget = budget_inr if budget_inr is not None else capital_inr * risk.risk_per_trade_pct / 100
    out = OptionsPlan(underlying=underlying, status="no_trade", budget_inr=budget)
    if fno_allowed is False:
        out.reasons.append("You said F&O is not for you.")
        return out
    if not usable(opt) or opt is None:
        out.reasons.append("No usable option-chain analysis (no recent chain snapshot).")
        return out
    out.sources = list(opt.evidence_refs)
    liquid = {f.key: f.value for f in opt.facts if f.key.startswith("atm_") and "liquid" in f.key}
    if not liquid or not all(v is True for v in liquid.values()):
        out.reasons.append("ATM options fail the liquidity filter (spread/OI/volume).")
        return out
    calcs = {c.id: c for c in opt.calculations}
    labels = {f.key: f.label for f in opt.facts}
    for cid, c in calcs.items():
        if not cid.endswith(".max_loss_per_lot") or c.value is None or c.value <= 0:
            continue
        kind = cid.removesuffix(".max_loss_per_lot")
        lots = int((budget / c.value).to_integral_value(rounding=ROUND_FLOOR))
        if lots < 1:
            out.reasons.append(f"{kind}: max loss {c.value} per lot is above the budget {budget}.")
            continue
        mp, be = calcs.get(f"{kind}.max_profit_per_lot"), calcs.get(f"{kind}.breakeven")
        label = labels.get(cid, "")
        legs = label[label.find("(") + 1 : label.rfind(")")] if "(" in label else ""
        out.structures.append(
            Structure(
                kind=kind,
                legs=legs,
                max_loss_per_lot=c.value,
                max_profit_per_lot=mp.value if mp else None,
                breakeven=be.value if be else None,
                lots=lots,
                total_max_loss=c.value * lots,
            )
        )
    if out.structures:
        out.status = "plan"
    elif not out.reasons:
        out.reasons.append("No defined-risk structure was computed for this chain.")
    return out

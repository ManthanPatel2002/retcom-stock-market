"""The validation engine: deterministic checks on an analysis and an optional trade plan.

Order of severity (worst wins; a passed check or a warning never upgrades the verdict):
rejected > insufficient_data > conflicting_evidence > no_suitable_setup > conditional > ok.
"ok" needs a plan from an approved strategy version: ad-hoc chat ideas are at best "conditional"
(research only), because no out-of-sample evidence backs them."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from functools import lru_cache
from importlib import resources
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from retcom_market.advisor import scan
from retcom_market.advisor.models import Bias, Timeframe
from retcom_market.advisor.newscheck import WINDOW_DAYS
from retcom_market.advisor.risk import RiskConfig, load_risk_config
from retcom_market.specialists.contract import SpecialistResult
from retcom_market.specialists.inputs import IST
from retcom_market.validation import calc, contradictions
from retcom_market.validation.models import (
    RANK,
    Check,
    ValidationInput,
    ValidationResult,
    Verdict,
)

D = Decimal


class ValidationCfg(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    clock_skew_s: int = Field(ge=0, le=600)
    intraday_quote_max_age_s: int = Field(ge=10, le=3600)
    price_mismatch_pct: Decimal = Field(gt=0, le=100)
    entry_max_distance_pct: Decimal = Field(gt=0, le=100)
    max_order_pct_of_adv: Decimal = Field(gt=0, le=100)
    event_soon_minutes: int = Field(ge=0, le=1440)


@lru_cache(maxsize=1)
def load_cfg() -> ValidationCfg:
    raw = resources.files("retcom_market.validation").joinpath("defaults/validation.toml")
    return ValidationCfg.model_validate(tomllib.loads(raw.read_text(encoding="utf-8")))


@dataclass
class _Acc:
    checks: list[Check]

    def add(self, cid: str, passed: bool, effect: Verdict, reason: str = "") -> None:
        self.checks.append(
            Check(id=cid, passed=passed, effect=effect, reason="" if passed else reason)
        )


def _by_agent(rs: tuple[SpecialistResult, ...], agent: str) -> SpecialistResult | None:
    return next((r for r in rs if r.agent == agent), None)


def _provenance(v: ValidationInput, cfg: ValidationCfg, acc: _Acc) -> None:
    future = v.now + timedelta(seconds=cfg.clock_skew_s)
    times = [f.as_of for r in v.specialists for f in r.facts if f.as_of is not None]
    if v.quote:
        times.append(v.quote.ts)
    acc.add(
        "no_future_timestamps",
        all(t <= future for t in times),
        "rejected",
        "A data timestamp is in the future.",
    )
    unsourced = [
        r.agent
        for r in v.specialists
        if r.status in ("ok", "partial")
        and r.view
        and r.view.bias is not Bias.NEUTRAL
        and not r.evidence_refs
    ]
    acc.add(
        "specialists_have_evidence",
        not unsourced,
        "rejected",
        f"Directional view without evidence: {', '.join(unsourced)}.",
    )
    if v.plan is not None:
        acc.add(
            "plan_has_sources",
            bool(v.plan.snapshot_ids),
            "rejected",
            "The trade plan does not name its data snapshots.",
        )


def _data(v: ValidationInput, risk: RiskConfig, cfg: ValidationCfg, acc: _Acc) -> None:
    tech = _by_agent(v.specialists, "technical-trader")
    if v.plan is not None:
        acc.add(
            "technical_analysis_present",
            tech is not None and tech.status in ("ok", "partial"),
            "insufficient_data",
            "No usable technical analysis for the levels.",
        )
    if v.plan is None:
        return
    if v.quote is None and v.last_bar is None:
        acc.add("price_available", False, "insufficient_data", "No current price.")
        return
    max_age = timedelta(hours=risk.max_data_age_hours[Timeframe(v.horizon)])
    if v.horizon == "intraday":
        fresh = (
            v.quote is not None
            and v.quote.live
            and v.now - v.quote.ts <= timedelta(seconds=cfg.intraday_quote_max_age_s)
        )
        acc.add(
            "intraday_live_quote",
            fresh,
            "insufficient_data",
            f"Intraday levels need a live quote at most {cfg.intraday_quote_max_age_s} s old.",
        )
    else:
        ts = v.quote.ts if v.quote else None
        bar_ok = v.last_bar is not None
        quote_ok = ts is not None and v.now - ts <= max_age
        acc.add(
            "price_fresh",
            quote_ok or bar_ok,
            "insufficient_data",
            f"Price data older than {risk.max_data_age_hours[Timeframe(v.horizon)]} h.",
        )
        acc.add(
            "quote_live",
            bool(v.quote and v.quote.live),
            "conditional",
            "No live quote: levels use the last close; recheck the price before acting.",
        )
    if v.quote is not None and v.last_bar is not None:
        gap = abs(v.quote.price - v.last_bar.close) / v.last_bar.close * 100
        acc.add(
            "price_consistent",
            gap <= cfg.price_mismatch_pct,
            "insufficient_data",
            f"Quote and last close differ by {gap.quantize(D('0.1'))}% (check symbol or "
            "corporate action).",
        )


def _trade_math(
    v: ValidationInput, risk: RiskConfig, cfg: ValidationCfg, acc: _Acc, out: dict[str, Any]
) -> None:
    p = v.plan
    if p is None:
        return
    rr = calc.risk_reward(p.side, p.entry, p.stop, p.targets, D("0.01"))
    acc.add(
        "stop_side",
        "stop_on_wrong_side" not in rr.errors,
        "rejected",
        "Stop is on the wrong side of the entry.",
    )
    acc.add(
        "target_side",
        "target_on_wrong_side" not in rr.errors,
        "rejected",
        "A target is on the wrong side of the entry.",
    )
    if rr.errors:
        return
    if p.target_weights:
        reward = sum(
            (r * w / 100 for r, w in zip(rr.r_multiples, p.target_weights, strict=True)), D(0)
        ).quantize(D("0.01"))
    else:
        reward = rr.r_multiples[0]  # conservative: first target only
    out["r_multiples"], out["reward_risk"] = tuple(rr.r_multiples), reward
    need = risk.min_reward_risk[Timeframe(p.horizon)]
    acc.add(
        "min_reward_risk",
        reward >= need,
        "rejected",
        f"Reward/risk {reward} is below the {p.horizon} minimum {need}.",
    )
    if v.atr is not None:
        dist = abs(p.entry - p.stop) / v.atr
        acc.add(
            "stop_atr_band",
            risk.stop_min_atr <= dist <= risk.stop_max_atr,
            "rejected",
            f"Stop is {dist.quantize(D('0.01'))}×ATR away; allowed "
            f"{risk.stop_min_atr}–{risk.stop_max_atr}×ATR.",
        )
    else:
        acc.add("stop_atr_band", False, "conditional", "ATR unknown: stop distance not checked.")
    ref = v.quote.price if v.quote else (v.last_bar.close if v.last_bar else None)
    if ref is not None:
        dist_pct = abs(p.entry - ref) / ref * 100
        acc.add(
            "entry_near_price",
            dist_pct <= cfg.entry_max_distance_pct,
            "rejected",
            f"Entry is {dist_pct.quantize(D('0.1'))}% from the current price.",
        )


def _liquidity_size(v: ValidationInput, risk: RiskConfig, cfg: ValidationCfg, acc: _Acc) -> None:
    p = v.plan
    if p is None or p.instrument_kind != "equity":
        return
    if v.adv_inr is None:
        acc.add("liquidity_known", False, "conditional", "ADV unknown: liquidity not checked.")
    else:
        acc.add(
            "adv_floor",
            v.adv_inr >= scan.ADV_MIN_INR,
            "rejected",
            f"20-day ADV below ₹{scan.ADV_MIN_INR / D(10**7)} crore.",
        )
        impact = scan.impact_estimate(v.adv_inr)
        acc.add(
            "impact_cost",
            impact <= risk.max_impact_cost_pct,
            "rejected",
            f"Estimated impact {impact}% above {risk.max_impact_cost_pct}%.",
        )
    if v.size is None:
        return
    acc.add(
        "quantity_positive",
        v.size.quantity >= 1,
        "rejected",
        "The risk budget does not allow even one share or lot.",
    )
    acc.add(
        "risk_within_budget",
        v.size.risk_inr <= v.size.budget_inr,
        "rejected",
        "Risk including costs is above the per-trade budget.",
    )
    if v.adv_inr:
        pct = v.size.position_value_inr / v.adv_inr * 100
        acc.add(
            "order_vs_adv",
            pct <= cfg.max_order_pct_of_adv,
            "conditional",
            f"Position is {pct.quantize(D('0.01'))}% of ADV (> {cfg.max_order_pct_of_adv}%): "
            "split the entry.",
        )
    cap = v.preferences.max_position_pct or risk.max_position_pct
    if v.capital_inr:
        pos_pct = v.size.position_value_inr / v.capital_inr * 100
        acc.add(
            "max_position",
            pos_pct <= cap,
            "conditional",
            f"Position is {pos_pct.quantize(D('0.1'))}% of capital (cap {cap}%).",
        )


def _context(v: ValidationInput, risk: RiskConfig, cfg: ValidationCfg, acc: _Acc) -> None:
    p = v.plan
    if p is not None:
        allowed = (v.regime or {}).get("allowed_styles")
        if not isinstance(allowed, dict) or p.style is None or p.style not in allowed:
            acc.add("regime_fit", False, "conditional", "Regime fit unknown for this setup.")
        else:
            fit = allowed[p.style]
            acc.add(
                "regime_allows",
                fit != "no",
                "no_suitable_setup",
                f"The current regime does not allow {p.style}.",
            )
            acc.add(
                "regime_full",
                fit != "caution",
                "conditional",
                f"Regime says caution for {p.style}: half size at most.",
            )
        if v.regime_as_of is not None:
            age = v.now - v.regime_as_of
            acc.add(
                "regime_fresh",
                age <= timedelta(hours=risk.max_regime_age_hours[Timeframe(p.horizon)]),
                "conditional",
                "The regime snapshot is stale.",
            )
        if p.strategy_id is None:
            acc.add(
                "validated_strategy",
                False,
                "conditional",
                "Not from a validated strategy: research idea only, no backtest evidence.",
            )
        elif v.eligibility is None:
            acc.add(
                "lifecycle_known", False, "insufficient_data", "Strategy lifecycle status unknown."
            )
        else:
            acc.add(
                "lifecycle_eligible",
                v.eligibility.allowed,
                "rejected",
                f"Strategy status '{v.eligibility.status}' may not produce ideas.",
            )
            acc.add(
                "lifecycle_validated",
                v.eligibility.validation == "validated",
                "conditional",
                "Strategy version is not approved yet (unvalidated paper).",
            )
    window = timedelta(days=WINDOW_DAYS.get(v.horizon, 1))
    high = [e for e in v.events if e.impact == "high" and v.now <= e.at <= v.now + window]
    soon = [e for e in high if e.at <= v.now + timedelta(minutes=cfg.event_soon_minutes)]
    if p is not None and v.horizon == "intraday":
        acc.add(
            "no_event_imminent",
            not soon,
            "rejected",
            f"High-impact event within {cfg.event_soon_minutes} min: no new intraday ideas.",
        )
    acc.add(
        "no_event_in_window",
        not high,
        "conditional",
        "High-impact event inside the holding window: "
        + "; ".join(f"{e.title[:80]} ({e.at.astimezone(IST):%d %b %H:%M} IST)" for e in high[:3]),
    )
    if v.news_feed_ok is not None:
        acc.add(
            "news_feed_ok",
            v.news_feed_ok,
            "conditional",
            "The news feed is stale or down: recent news may be missing.",
        )
    for r in v.specialists:
        if r.status in ("failed", "timeout", "cancelled"):
            acc.add(f"specialist_{r.agent}", False, "conditional", f"{r.agent} did not run.")


def _suitability(v: ValidationInput, acc: _Acc) -> None:
    p, pref = v.plan, v.preferences
    if p is None:
        return
    if pref.horizons:
        acc.add(
            "pref_horizon",
            p.horizon in pref.horizons,
            "conditional",
            f"You said you prefer {', '.join(pref.horizons)}; this is {p.horizon}.",
        )
    if p.instrument_kind != "equity" and pref.fno_allowed is False:
        acc.add("pref_fno", False, "rejected", "You said F&O is not for you.")
    if pref.risk_tolerance == "low" and p.horizon == "intraday":
        acc.add(
            "pref_risk",
            False,
            "conditional",
            "Intraday trading is high risk for a low risk tolerance.",
        )


def validate(
    v: ValidationInput, risk: RiskConfig | None = None, cfg: ValidationCfg | None = None
) -> ValidationResult:
    risk = risk or load_risk_config()
    cfg = cfg or load_cfg()
    acc = _Acc([])
    out: dict[str, Any] = {}
    _provenance(v, cfg, acc)
    _data(v, risk, cfg, acc)
    _trade_math(v, risk, cfg, acc, out)
    _liquidity_size(v, risk, cfg, acc)
    _context(v, risk, cfg, acc)
    _suitability(v, acc)
    found = contradictions.find(v.specialists, v.plan)
    acc.add(
        "no_contradictions", not found, "conflicting_evidence", "; ".join(c.detail for c in found)
    )
    tech = _by_agent(v.specialists, "technical-trader")
    if v.plan is None and (tech is None or tech.status not in ("ok", "partial")):
        # other specialists may be fine, but without price analysis there are no levels at all
        acc.add(
            "technical_usable",
            False,
            "insufficient_data",
            "No usable price analysis: entry levels cannot be computed.",
        )
    if v.plan is None and tech is not None and tech.status in ("ok", "partial"):
        setup = tech.view is not None and tech.view.bias is not Bias.NEUTRAL
        acc.add(
            "setup_present", setup, "no_suitable_setup", "No directional technical setup right now."
        )
    useful = [r for r in v.specialists if r.status in ("ok", "partial")]
    if v.specialists and not useful:
        acc.add("any_analysis", False, "insufficient_data", "No specialist had enough data.")
    verdict: Verdict = "ok"
    for c in acc.checks:
        if not c.passed and RANK[c.effect] > RANK[verdict]:
            verdict = c.effect
    reasons = tuple(dict.fromkeys(c.reason for c in acc.checks if not c.passed and c.reason))
    return ValidationResult(
        verdict=verdict,
        checks=tuple(acc.checks),
        reasons=reasons,
        contradictions=tuple(found),
        show_trade_plan=v.plan is not None and verdict in ("ok", "conditional"),
        show_levels=verdict not in ("rejected", "insufficient_data"),
        r_multiples=out.get("r_multiples", ()),
        reward_risk=out.get("reward_risk"),
        as_of=v.now,
    )

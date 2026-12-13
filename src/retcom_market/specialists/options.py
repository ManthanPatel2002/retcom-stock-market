"""Option-chain specialist: PCR, max pain, OI walls, IV rank, liquidity and defined-risk debit
spreads from one stored chain snapshot (``advisor/options``). No snapshot means
``insufficient_data``: chain history is not collected yet (docs/advisor-chat/AUDIT.md). OI does not
tell direction on its own, so the view is always neutral."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal

from retcom_market.advisor import options as opt
from retcom_market.advisor.models import AgentView, Bias, DataFreshness
from retcom_market.specialists._build import Builder, q
from retcom_market.specialists.config import SpecialistsCfg
from retcom_market.specialists.contract import (
    Level,
    LevelKind,
    SpecialistId,
    SpecialistResult,
    Status,
    empty,
)
from retcom_market.specialists.inputs import ChainInput, Request
from retcom_market.specialists.technical import HORIZON

AGENT: SpecialistId = "option-trader"
KNOWLEDGE = (
    "knowledge/14-derivatives/oi-and-option-chain-analysis.md",
    "knowledge/14-derivatives/implied-volatility.md",
    "knowledge/14-derivatives/option-strategy-selection-and-risk.md",
)


def run(
    req: Request, ch: ChainInput | None, cfg: SpecialistsCfg, *, started_at: datetime | None = None
) -> SpecialistResult:
    t0 = started_at or req.now
    if ch is None or not ch.chain.strikes:
        return empty(
            AGENT,
            req.instrument,
            "insufficient_data",
            t0,
            req.now,
            missing=("option chain: no stored snapshot for this underlying",),
        )
    if ch.fetched_at > req.now:
        return empty(
            AGENT,
            req.instrument,
            "insufficient_data",
            t0,
            req.now,
            missing=("option chain rejected: snapshot dated after the decision time",),
        )
    c = ch.chain
    age = Decimal(int((req.now - ch.fetched_at).total_seconds() // 60))
    fresh = age <= cfg.freshness.chain_max_age_min
    b = Builder(ch.snapshot_id, ch.fetched_at)
    missing: list[str] = []
    if not fresh:
        missing.append(
            f"option chain stale: {age} min old (limit {cfg.freshness.chain_max_age_min})"
        )
    b.fact("spot", "Underlying spot in the snapshot", c.spot, "INR")
    b.fact("expiry", "Expiry", ch.expiry.isoformat())
    b.fact("lot_size", "Lot size", Decimal(c.lot_size), "units")
    b.calc("pcr_oi", "Put-call ratio (OI)", "sum(put OI) / sum(call OI)", q(opt.pcr_oi(c), "ratio"))
    b.calc(
        "pcr_change_oi",
        "Put-call ratio (change in OI)",
        "sum(put dOI) / sum(call dOI)",
        q(opt.pcr_change_oi(c), "ratio"),
    )
    mp = opt.max_pain(c)
    b.calc("max_pain", "Max pain strike", "strike minimising option writers' payout", mp, "INR")
    walls = opt.oi_walls(c, top=3)
    lv: list[Level] = []
    wall_kinds: tuple[tuple[str, LevelKind, str], ...] = (
        ("put_oi_support", "support", "Highest put OI strike"),
        ("call_oi_resistance", "resistance", "Highest call OI strike"),
    )
    for key, kind, label in wall_kinds:
        if walls[key]:
            top = walls[key][0]
            b.calc(
                f"oi_wall_{kind}",
                label,
                f"argmax(OI) over strikes ({key})",
                top,
                "INR",
                {"top3": ", ".join(str(x) for x in walls[key])},
            )
            lv.append(
                Level(
                    kind=kind,
                    price=top,
                    basis=f"oi_wall_{kind}",
                    note="OI wall, not a forecast",
                )
            )
    atm = opt.atm_strike(c)
    if atm is not None:
        b.fact("atm_strike", "ATM strike", atm.strike, "INR")
        for side, quote in (("call", atm.call), ("put", atm.put)):
            if quote.iv is not None:
                b.fact(f"atm_{side}_iv", f"ATM {side} IV", quote.iv, "%")
            b.fact(
                f"atm_{side}_liquid",
                f"ATM {side} passes the liquidity filter",
                opt.is_liquid(quote, is_index=c.is_index),
            )
        iv_now = atm.call.iv
        if iv_now is not None and ch.iv_history:
            rank, pct = opt.iv_rank(ch.iv_history, iv_now)
            b.calc(
                "iv_rank",
                "IV rank",
                "(iv - min) / (max - min) * 100",
                q(rank, "pct"),
                "%",
                {"history_days": str(len(ch.iv_history))},
            )
            b.calc(
                "iv_percentile", "IV percentile", "share of days with lower IV", q(pct, "pct"), "%"
            )
        if not ch.iv_history:
            missing.append("IV history: needed for IV rank")
    else:
        missing.append("ATM strike: no strike with both legs quoted")
    direction: Literal["bull", "bear"]
    for direction in ("bull", "bear"):
        s = opt.debit_spread(c, direction)
        if s is None:
            continue
        legs = "; ".join(f"{a} {t} {k} @ {p}" for a, t, k, p in s.legs)
        b.calc(
            f"{s.kind}.max_loss_per_lot",
            f"{s.kind}: max loss per lot ({legs})",
            "net_debit * lot_size",
            s.net_debit * c.lot_size,
            "INR",
        )
        if s.max_profit is not None:
            b.calc(
                f"{s.kind}.max_profit_per_lot",
                f"{s.kind}: max profit per lot",
                "(width - net_debit) * lot_size",
                s.max_profit * c.lot_size,
                "INR",
            )
        b.calc(
            f"{s.kind}.breakeven",
            f"{s.kind}: breakeven at expiry",
            "long strike ± debit",
            s.breakeven,
            "INR",
        )
    if not fresh:
        lv = []
    status: Status = "partial" if missing else "ok"
    return SpecialistResult(
        agent=AGENT,
        status=status,
        instrument=req.instrument,
        started_at=t0,
        finished_at=req.now,
        data_freshness={"option_chain": DataFreshness(age_min=age, ok=fresh)},
        facts=tuple(b.facts),
        calculations=tuple(b.calcs),
        view=AgentView(
            instrument=req.instrument,
            bias=Bias.NEUTRAL,
            strength=Decimal(0),
            horizon=HORIZON[req.horizon],
        ),
        levels=tuple(lv),
        missing_data=tuple(missing),
        limitations=(
            "OI walls and max pain describe positioning; they do not predict direction.",
            "Spread prices assume paying the ask and receiving the bid (conservative).",
        ),
        evidence_refs=(ch.snapshot_id,),
        knowledge_used=KNOWLEDGE,
    )

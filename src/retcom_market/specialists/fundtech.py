"""Fundamentals + technicals specialist: combines the two results with the fixed thresholds of
the F+T templates (``swing_ft``: close > SMA50 > SMA200; ``longterm_ft``: factor_v1 score >=
fund_min, no red flags). It reads only the two results, never the raw data, and copies the facts
it uses with their original sources. Disagreement is reported, never averaged away."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from retcom_market.advisor.models import AgentView, Bias
from retcom_market.specialists.config import SpecialistsCfg
from retcom_market.specialists.contract import (
    EMPTY_STATUSES,
    Fact,
    SpecialistId,
    SpecialistResult,
    Status,
    empty,
)
from retcom_market.specialists.inputs import Request
from retcom_market.specialists.technical import HORIZON

AGENT: SpecialistId = "fundtech-trader"
KNOWLEDGE = (
    "knowledge/20-recommendation-playbooks/swing-positional-playbook.md",
    "knowledge/20-recommendation-playbooks/long-term-investing-playbook.md",
)
FUND_KEYS = ("score_total", "red_flags", "period_end")
TECH_KEYS = ("close", "sma50", "sma200", "trend")


def _dec(f: Fact | None) -> Decimal | None:
    return f.value if f is not None and isinstance(f.value, Decimal) else None


def _facts(r: SpecialistResult, keys: tuple[str, ...]) -> dict[str, Fact]:
    return {f.key: f for f in r.facts if f.key in keys}


def run(
    req: Request,
    fund: SpecialistResult,
    tech: SpecialistResult,
    cfg: SpecialistsCfg,
    *,
    started_at: datetime | None = None,
) -> SpecialistResult:
    t0 = started_at or req.now
    gaps = [
        f"{r.agent}: {r.status}"
        for r in (fund, tech)
        if r.status in EMPTY_STATUSES or r.status == "insufficient_data"
    ]
    if gaps:
        return empty(AGENT, req.instrument, "insufficient_data", t0, req.now, missing=tuple(gaps))
    ff, tf = _facts(fund, FUND_KEYS), _facts(tech, TECH_KEYS)
    missing = [f"{r.agent}: {m}" for r in (fund, tech) for m in r.missing_data][:10]
    score = ff.get("score_total")
    flags = ff.get("red_flags")
    f_pass: bool | None = None
    total = _dec(score)
    if total is not None and flags is not None:
        f_pass = flags.value == "none" and total >= cfg.fundtech.fund_min
    close = tf.get("close")
    c, a50, a200 = _dec(close), _dec(tf.get("sma50")), _dec(tf.get("sma200"))
    trend = tf.get("trend")
    t_pass: bool | None = None
    if c is not None and a50 is not None and a200 is not None:
        t_pass = c > a50 > a200 and trend is not None and trend.value == "up"
    if f_pass is None:
        missing.append("fundamental score or red flags not available")
    if t_pass is None:
        missing.append("close / SMA50 / SMA200 not available")
    facts = [*ff.values(), *tf.values()]
    if f_pass is not None and score is not None:
        facts.append(
            Fact(
                key="f_pass",
                label=f"Score >= {cfg.fundtech.fund_min} and no red flags",
                value=f_pass,
                source=score.source,
            )
        )
    if t_pass is not None and close is not None:
        facts.append(
            Fact(
                key="t_pass",
                label="Close > SMA50 > SMA200 and trend up",
                value=t_pass,
                source=close.source,
            )
        )
    risks: list[str] = []
    fb = fund.view.bias if fund.view else Bias.NEUTRAL
    tb = tech.view.bias if tech.view else Bias.NEUTRAL
    if {fb, tb} == {Bias.BULL, Bias.BEAR}:
        risks.append(f"Fundamentals ({fb}) and technicals ({tb}) disagree.")
    if f_pass and t_pass:
        bias = Bias.BULL
        fs = fund.view.strength if fund.view else Decimal(0)
        ts = tech.view.strength if tech.view else Decimal(0)
        strength = ((fs + ts) / 2).quantize(Decimal("0.01"))
    elif fb is Bias.BEAR or tb is Bias.BEAR:
        bias, strength = Bias.BEAR, Decimal("0.5")
    else:
        bias, strength = Bias.NEUTRAL, Decimal(0)
    refs = tuple(dict.fromkeys([*fund.evidence_refs, *tech.evidence_refs]))
    snaps = tuple(dict.fromkeys(f.source for f in facts))
    status: Status = "partial" if missing else "ok"
    return SpecialistResult(
        agent=AGENT,
        status=status,
        instrument=req.instrument,
        started_at=t0,
        finished_at=req.now,
        data_freshness={**fund.data_freshness, **tech.data_freshness},
        facts=tuple(facts),
        view=AgentView(
            instrument=req.instrument,
            bias=bias,
            strength=strength,
            horizon=HORIZON[req.horizon],
            evidence=(f"f_pass={f_pass}", f"t_pass={t_pass}"),
            snapshot_ids=snaps if bias is not Bias.NEUTRAL else (),
        ),
        risks=tuple(risks),
        missing_data=tuple(missing),
        limitations=(f"fund_min {cfg.fundtech.fund_min} is the longterm_ft default ([Strategy]).",),
        evidence_refs=refs,
        knowledge_used=KNOWLEDGE,
    )

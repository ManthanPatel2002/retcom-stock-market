"""Fundamental specialist: point-in-time annual row, metrics, factor_v1 score and red flags.

Reuses ``retcom_market.fundamentals`` (pit.as_of, compute, score). Freshness is the age rule from
``specialists.toml``; the per-category policy (``fundamentals.freshness``) is audit-only by design
(tests/fundamentals/test_freshness.py) and is not applied here. It never fills a missing input with
a neutral value: a gap is listed and makes the result ``partial``."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from retcom_market import fundamentals as fe
from retcom_market.advisor.models import AgentView, Bias, DataFreshness
from retcom_market.fundamentals import pit
from retcom_market.specialists._build import Builder, q
from retcom_market.specialists.config import SpecialistsCfg
from retcom_market.specialists.contract import SpecialistId, SpecialistResult, Status, empty
from retcom_market.specialists.inputs import IST, FundamentalsInput, Request
from retcom_market.specialists.technical import HORIZON

AGENT: SpecialistId = "fundamental-trader"
PROFILE = "factor_v1"
KNOWLEDGE = (
    "knowledge/03-fundamental-analysis/key-ratios.md",
    "knowledge/03-fundamental-analysis/earnings-quality-red-flags.md",
    "knowledge/03-fundamental-analysis/screening-checklist.md",
)


def _date(v: object) -> date | None:
    if isinstance(v, date):
        return v
    try:
        return date.fromisoformat(str(v))
    except ValueError:
        return None


def clean_rows(rows: Sequence[Mapping[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    """Rows with valid ``period_end`` and ``filed_on`` dates (filed on or after the period end);
    the count of rejected rows. Untrusted data: a bad row is dropped, never guessed."""
    out: list[dict[str, Any]] = []
    bad = 0
    for r in rows:
        pe, fo = _date(r.get("period_end")), _date(r.get("filed_on"))
        if pe is None or fo is None or fo < pe:
            bad += 1
            continue
        out.append({**r, "period_end": pe.isoformat(), "filed_on": fo})
    return out, bad


def run(
    req: Request,
    fin: FundamentalsInput | None,
    cfg: SpecialistsCfg,
    *,
    price: Decimal | None,
    price_ref: str | None = None,
    started_at: datetime | None = None,
) -> SpecialistResult:
    """``price``: the decision-day close (needed for valuation); ``price_ref``: its snapshot id."""
    t0 = started_at or req.now
    if fin is None or not fin.rows:
        return empty(
            AGENT,
            req.instrument,
            "insufficient_data",
            t0,
            req.now,
            missing=("fundamentals: no filed annual results for this symbol",),
        )
    today = req.now.astimezone(IST).date()
    rows, bad = clean_rows(fin.rows)
    row = pit.as_of(rows, today)
    if row is None:
        return empty(
            AGENT,
            req.instrument,
            "insufficient_data",
            t0,
            req.now,
            missing=(f"fundamentals: nothing filed on or before {today.isoformat()}",),
        )
    age = pit.age_days(row, today)
    fresh = age <= cfg.freshness.fundamentals_max_age_days
    b = Builder(fin.snapshot_id, None)
    missing: list[str] = [f"fundamentals: {bad} row(s) rejected (bad dates)"] if bad else []
    b.fact("period_end", "Financial year end", str(row["period_end"]))
    b.fact("filed_on", "Filed on", str(row["filed_on"]))
    b.fact("age_days", "Days since period end", Decimal(age), "days")
    if not fresh:
        missing.append(
            f"fundamentals stale: period ended {age} days ago "
            f"(limit {cfg.freshness.fundamentals_max_age_days})"
        )
    if price is None:
        m = fe.compute(fe.usable(row), None)
        for k, v in m.values.items():
            unit = fe.METRICS[k].unit if k in fe.METRICS else ""
            b.calc(
                k,
                k.replace("_", " "),
                fe.METRICS[k].formula if k in fe.METRICS else k,
                q(v, "ratio"),
                unit,
            )
        missing.append("decision-day price: valuation and the factor_v1 score need it")
        return SpecialistResult(
            agent=AGENT,
            status="partial",
            instrument=req.instrument,
            started_at=t0,
            finished_at=req.now,
            data_freshness={"fundamentals": DataFreshness(age_min=Decimal(age * 1440), ok=fresh)},
            facts=tuple(b.facts),
            calculations=tuple(b.calcs),
            missing_data=tuple(missing),
            evidence_refs=(fin.snapshot_id,),
            knowledge_used=KNOWLEDGE,
            view=AgentView(
                instrument=req.instrument,
                bias=Bias.NEUTRAL,
                strength=Decimal(0),
                horizon=HORIZON[req.horizon],
            ),
        )
    s = fe.score(row, PROFILE, price=price, today=today)
    if price_ref:
        b.fact("price", "Decision-day price used for valuation", price, "INR", source=price_ref)
    for k, v in s.metrics.items():
        unit = fe.METRICS[k].unit if k in fe.METRICS else ""
        formula = fe.METRICS[k].formula if k in fe.METRICS else k
        b.calc(k, k.replace("_", " "), formula, q(v, "ratio"), unit)
    b.fact("score_total", f"{PROFILE} score", Decimal(s.total), f"/{s.out_of}")
    b.fact("score_profile_hash", "Scoring profile hash", s.profile_hash)
    for name, pts in s.pillars.items():
        b.fact(f"pillar.{name}", f"Pillar points: {name}", Decimal(pts))
    b.fact("red_flags", "Red flags raised", ", ".join(s.red_flags) or "none")
    if s.unchecked_flags:
        b.fact(
            "unchecked_flags",
            "Red flags not checkable (input absent)",
            ", ".join(s.unchecked_flags),
        )
    for k, why in list(s.missing.items())[:8]:
        if why.startswith("missing input"):
            missing.append(f"{k}: {why}")
    risks = [f"red flag: {f}" for f in s.red_flags]
    risks += [f"caveat: {c}" for c in s.caveats]
    share = (Decimal(s.total) / Decimal(s.out_of)).quantize(Decimal("0.01"))
    if s.red_flags:
        bias, strength = Bias.BEAR, Decimal(1)
    elif fresh and s.complete and Decimal(s.total) >= cfg.fundtech.fund_min:
        bias, strength = Bias.BULL, share
    else:
        bias, strength = Bias.NEUTRAL, Decimal(0)
    snaps = (fin.snapshot_id,) + ((price_ref,) if price_ref else ())
    view = AgentView(
        instrument=req.instrument,
        bias=bias,
        strength=strength,
        horizon=HORIZON[req.horizon],
        evidence=(f"{PROFILE} {s.total}/{s.out_of}", f"red flags: {len(s.red_flags)}"),
        snapshot_ids=snaps if bias is not Bias.NEUTRAL else (),
    )
    status: Status = "partial" if missing else "ok"
    return SpecialistResult(
        agent=AGENT,
        status=status,
        instrument=req.instrument,
        started_at=t0,
        finished_at=req.now,
        data_freshness={"fundamentals": DataFreshness(age_min=Decimal(age * 1440), ok=fresh)},
        facts=tuple(b.facts),
        calculations=tuple(b.calcs),
        view=view,
        risks=tuple(risks[:20]),
        missing_data=tuple(missing),
        limitations=(
            f"Score threshold {cfg.fundtech.fund_min} is a [Strategy] choice.",
            "Annual data only; quarterly trends are not scored.",
        ),
        evidence_refs=snaps,
        knowledge_used=KNOWLEDGE,
        ranking_score=share,
    )

"""News specialist: recent company news and scheduled high-impact events, with sources and times.

Headlines are third-party text (untrusted data). There is no sentiment model, so this specialist
never gives a direction: it lists what happened and what is scheduled, and flags event risk
(knowledge/news/NEWS-CHECK-WORKFLOW.md)."""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal

from retcom_market.advisor.models import AgentView, Bias, DataFreshness
from retcom_market.specialists._build import Builder
from retcom_market.specialists.config import SpecialistsCfg
from retcom_market.specialists.contract import SpecialistId, SpecialistResult, Status, empty
from retcom_market.specialists.inputs import IST, NewsInput, Request
from retcom_market.specialists.technical import HORIZON

AGENT: SpecialistId = "news-trader"
MAX_ITEMS = 8
KNOWLEDGE = (
    "knowledge/news/NEWS-CHECK-WORKFLOW.md",
    "knowledge/news/news-impact-playbook.md",
    "knowledge/ai/nlp/news-relevance-credibility-and-event-signals.md",
)


def _ist(t: datetime) -> str:
    return t.astimezone(IST).strftime("%Y-%m-%d %H:%M IST")


def run(
    req: Request, news: NewsInput | None, cfg: SpecialistsCfg, *, started_at: datetime | None = None
) -> SpecialistResult:
    t0 = started_at or req.now
    if news is None:
        return empty(
            AGENT, req.instrument, "insufficient_data", t0, req.now, missing=("news: not loaded",)
        )
    window = timedelta(hours=cfg.freshness.news_window_hours)
    items = sorted(
        (i for i in news.items if req.now - window <= i.published_at <= req.now),
        key=lambda i: (i.published_at, i.id),
        reverse=True,
    )
    b = Builder(news.snapshot_id, req.now)
    missing: list[str] = []
    if not news.feed_ok:
        missing.append("news feed unavailable: recent news may be missing")
    for s in news.sources_down[:5]:
        missing.append(f"news source down: {s}")
    b.fact(
        "news_count",
        f"Company news items, last {cfg.freshness.news_window_hours} h",
        Decimal(len(items)),
    )
    b.fact(
        "news_high_impact",
        "High-impact items in the window",
        Decimal(sum(1 for i in items if i.impact == "high")),
    )
    refs: list[str] = [news.snapshot_id]
    for i in items[:MAX_ITEMS]:
        ref = f"news:{i.id}"
        refs.append(ref)
        b.fact(
            f"news.{i.id}",
            f"{i.impact} impact, tier {i.tier}, {_ist(i.published_at)}",
            i.title[:300],
            source=ref,
        )
    risks = [
        f"High-impact event: {e.title[:200]} ({e.country}, {_ist(e.at)})"
        for e in sorted(news.events, key=lambda e: e.at)
        if e.impact == "high" and e.at >= req.now
    ][:10]
    latest = items[0].published_at if items else None
    age = None if latest is None else Decimal(int((req.now - latest).total_seconds() // 60))
    status: Status = "partial" if missing else "ok"
    return SpecialistResult(
        agent=AGENT,
        status=status,
        instrument=req.instrument,
        started_at=t0,
        finished_at=req.now,
        data_freshness={"news": DataFreshness(age_min=age, ok=news.feed_ok)},
        facts=tuple(b.facts),
        view=AgentView(
            instrument=req.instrument,
            bias=Bias.NEUTRAL,
            strength=Decimal(0),
            horizon=HORIZON[req.horizon],
            evidence=(f"{len(items)} items",),
        ),
        risks=tuple(risks),
        missing_data=tuple(missing),
        limitations=(
            "No sentiment model: news is listed, not scored for direction.",
            "Headlines are third-party text; check the primary source (tier 1).",
        ),
        evidence_refs=tuple(refs),
        knowledge_used=KNOWLEDGE,
    )

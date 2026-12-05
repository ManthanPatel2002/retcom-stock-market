"""Render a run report (Markdown) from stored records. Paper trading only; not investment advice."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from retcom_market.advisor import db

IST = ZoneInfo("Asia/Kolkata")
DISCLAIMER = (
    "**Paper trading only (Phase 1). Not investment advice.** Confidence ranks ideas; it is not a "
    "probability of profit. You decide and place any real trade yourself."
)


def _q(x: Decimal | None, places: str = "0.01") -> str:
    return "-" if x is None else f"{x.quantize(Decimal(places)):,}"


def render(s: Session, run_id: str) -> str:
    run = s.get(db.Run, run_id)
    if run is None:
        raise LookupError("unknown run")
    recs = s.scalars(select(db.Recommendation).where(db.Recommendation.run_id == run_id)).all()
    vetoes = s.scalars(select(db.Veto).where(db.Veto.run_id == run_id)).all()
    reports = s.scalars(select(db.AgentReportRow).where(db.AgentReportRow.run_id == run_id)).all()
    snaps = s.scalars(select(db.Snapshot).where(db.Snapshot.run_id == run_id)).all()
    open_rows = s.scalars(
        select(db.Recommendation).where(db.Recommendation.status.in_(("open", "partial")))
    ).all()
    when = run.started_at.astimezone(IST)
    out: list[str] = [
        f"# Retcom Advisor — {run.type} run — {when:%a %d %b %Y %H:%M} IST",
        f"Run `{run.id}` · status {run.status}",
        "",
        DISCLAIMER,
        "",
    ]
    regime = next((x for x in snaps if x.kind == "regime"), None)
    news = next((x for x in snaps if x.kind == "news_check"), None)
    if regime:
        p = regime.payload
        out += [
            "## Market regime",
            f"Trend **{p.get('trend')}** · volatility **{p.get('vol')}** "
            f"(India VIX {p.get('vix')}) · "
            f"breadth **{p.get('breadth')}** · macro **{p.get('macro')}**",
            "",
        ]
    if news:
        n = news.payload
        out += ["## News check", f"Event mode: **{n.get('event_mode')}**."]
        out += [f"- {e}" for e in n.get("events_in_window", [])[:8]]
        out += [f"- {h}" for h in n.get("high_impact", [])[:8]]
        if n.get("sources_down"):
            out.append(f"- Sources down/stale: {', '.join(n['sources_down'])}")
        out.append("")
    out += ["## Recommendations", ""]
    if not recs:
        out += ["**No recommendation this run.** See vetoes and missing data below.", ""]
    for r in recs:
        c = r.record["computed"]
        rec = r.record
        tg = ", ".join(f"₹{_q(Decimal(t['price']))} ({t['pct_qty']}%)" for t in r.targets)
        out += [
            f"### {r.side.upper()} {r.symbol} ({r.exchange}, {r.segment}) — {r.timeframe}",
            "| Field | Value |",
            "|---|---|",
            f"| Entry | {r.entry_type} ₹{_q(r.entry)} "
            f"(valid until {r.valid_until.astimezone(IST):%d %b %H:%M} IST) |",
            f"| Stop loss | ₹{_q(r.stop_loss)} |",
            f"| Targets | {tg} |",
            f"| Quantity | {r.quantity} (lots {r.lots} × {r.lot_size}) |",
            f"| Risk | ₹{_q(r.risk_inr)} = {_q(r.risk_pct, '0.001')}% of capital "
            f"(incl. est. costs ₹{_q(r.costs_est_inr)}) |",
            f"| Reward:risk | {_q(r.reward_risk)} |",
            f"| Confidence | {r.confidence_band} ({r.confidence_score}/100) — not a probability |",
            f"| Invalidation | {rec['invalidation']['text']} (`{rec['invalidation']['rule']}`) |",
            f"| Strategy | {r.strategy_id} v{r.strategy_version} · evidence "
            f"{c['evidence'].get('used')} N={c['evidence'].get('n_used')}, "
            f"exp R={c['evidence'].get('expectancy_r_used')} · **{c['evidence'].get('status')}** |",
            f"| Time | {r.created_at.astimezone(IST):%d %b %Y %H:%M} IST |",
            "",
            "**Reasons**",
        ]
        for k in ("technical", "fundamental", "news", "flows"):
            for b in rec["reasons"].get(k, []):
                out.append(f"- *{k}*: {b}")
        out += [
            "",
            "**Agent votes:** "
            + ", ".join(f"{v['agent']} {v['bias']} ({v['strength']})" for v in rec["votes"]),
            "**Knowledge used:** " + ", ".join(f"`{k}`" for k in rec["knowledge_used"]),
            "**Data snapshots:** " + ", ".join(f"`{x}`" for x in rec["candidate"]["snapshot_ids"]),
            "",
        ]
    if vetoes:
        out += ["## Vetoed / not published", "| Symbol | Strategy | Reasons |", "|---|---|---|"]
        out += [f"| {v.symbol} | {v.strategy_id} | {', '.join(v.reasons)} |" for v in vetoes]
        out.append("")
    missing: set[str] = set()
    for rep in reports:
        missing.update(rep.report.get("missing_data", []))
    if missing:
        out += ["## Missing or stale data (confidence lowered or ideas skipped)"]
        out += [f"- {m}" for m in sorted(missing)]
        out.append("")
    if reports:
        out += ["## Specialist summaries"]
        for rep in reports:
            notes = str(rep.report.get("notes", "")).strip().replace("\n", " ")
            out.append(f"- **{rep.agent}**: {notes[:400] or '(no notes)'}")
        out.append("")
    out += ["## Open paper positions", ""]
    if not open_rows:
        out.append("None.")
    for r in open_rows:
        pt = s.get(db.PaperTrade, r.id)
        out.append(
            f"- {r.symbol} {r.side} {r.timeframe}: entry ₹{_q(pt.entry_price if pt else None)}, "
            f"stop ₹{_q(r.stop_loss)}, open qty {pt.qty_open if pt else 0}"
        )
    return "\n".join(out) + "\n"


def write(s: Session, run_id: str, reports_dir: Path) -> Path:
    run = s.get(db.Run, run_id)
    if run is None:
        raise LookupError("unknown run")
    d = reports_dir / f"{run.started_at.astimezone(IST):%Y-%m-%d}"
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"{run.id}.md"
    path.write_text(render(s, run_id), encoding="utf-8")
    return path


def status_payload(s: Session) -> dict[str, Any]:
    runs = s.scalars(select(db.Run).order_by(db.Run.started_at.desc()).limit(5)).all()
    recs = s.scalars(
        select(db.Recommendation).where(
            db.Recommendation.status.in_(("proposed", "open", "partial"))
        )
    ).all()
    return {
        "last_runs": [{"id": r.id, "type": r.type, "status": r.status} for r in runs],
        "active_recommendations": [
            {"id": r.id, "symbol": r.symbol, "status": r.status, "timeframe": r.timeframe}
            for r in recs
        ],
    }

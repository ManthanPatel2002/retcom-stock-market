"""Read side: the JSON for the API, the deterministic summary, and the packs the two summary
writers read. Shows stored results only; a missing number stays missing."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from retcom_market.advisor import db
from retcom_market.agents import gates
from retcom_market.agents.registry import AGENTS
from retcom_market.llm.config import default_cfg as llm_cfg
from retcom_market.research import phase as ph
from retcom_market.research import session as rs
from retcom_market.research.config import default_cfg

WORKER_ALIVE = timedelta(minutes=2)
BRIEF = ("trades", "win_rate", "win_rate_ci95", "expectancy_r", "profit_factor",
         "max_drawdown_pct", "avg_win_r", "avg_loss_r", "net_inr_at_risk", "extended",
         "deflated_sharpe")  # fmt: skip
NOTE = "Paper research only. Past results do not promise future returns."


def json_safe(x: Any) -> Any:
    return json.loads(json.dumps(x, default=str))


def _iso(t: datetime | None) -> str | None:
    return None if t is None else t.isoformat()


# -- backtest results ----------------------------------------------------------------------------
def brief(v: db.StrategyVersion, split: str) -> dict[str, Any]:
    rep = (v.metrics or {}).get(split) or {}
    return {k: rep[k] for k in BRIEF if rep.get(k) is not None}


def test_result(v: db.StrategyVersion) -> dict[str, Any]:
    m = v.metrics or {}
    wf = m.get("walk_forward") or {}
    return {
        "strategy_id": v.strategy_id,
        "version": v.version,
        "params": dict(v.params or {}),
        "version_status": v.status,
        "passed": m.get("passed_backtest_gates") is True,
        "reasons": [str(x) for x in m.get("gate_reasons") or []],
        "notes": [str(x) for x in m.get("notes") or []],
        "in_sample": brief(v, "in_sample"),
        "out_of_sample": brief(v, "out_of_sample"),
        "periods": m.get("data_range") or {},
        "walk_forward": {k: wf.get(k) for k in ("pbo", "wfe", "n_variants") if k in wf},
        "evaluated_at": m.get("evaluated_at"),
    }


def gate_list() -> list[dict[str, str]]:
    return gates.checklist()


def _hypotheses(s: Session, sid: str) -> list[db.ResearchHypothesis]:
    h = db.ResearchHypothesis
    return list(s.scalars(select(h).where(h.session_id == sid).order_by(h.id)))


def tests(s: Session, sid: str) -> list[dict[str, Any]]:
    return [
        {
            "hypothesis_id": h.id,
            "agent": h.agent,
            "hypothesis": h.text,
            "versions_tried": h.trial_no,
            **h.result,
        }
        for h in _hypotheses(s, sid)
        if h.status in ("passed", "failed")
    ]


# -- session ---------------------------------------------------------------------------------------
def _stage_rows(s: Session, sid: str) -> list[db.ResearchStage]:
    st = db.ResearchStage
    return list(s.scalars(select(st).where(st.session_id == sid).order_by(st.position, st.key)))


def _result(rows: Sequence[db.ResearchStage], key: str) -> dict[str, Any]:
    return next((dict(x.result or {}) for x in rows if x.key == key
                 and x.status == "completed"), {})  # fmt: skip


def _decisions(s: Session, run_id: str | None) -> list[dict[str, Any]]:
    if run_id is None:
        return []
    d = db.Decision
    return [
        {
            "decision_id": x.id,
            "symbol": x.symbol,
            "horizon": x.horizon,
            "final": x.final,
            "status": x.status,
            "score": str(x.score),
            "threshold": str(x.threshold),
            "reason": x.reason,
            "rec_id": x.rec_id,
            "votes": x.votes,
        }
        for x in s.scalars(select(d).where(d.run_id == run_id).order_by(d.symbol).limit(100))
    ]


def _candidates(s: Session, run_id: str | None) -> list[dict[str, Any]]:
    if run_id is None:
        return []
    c = db.AgentCandidate
    return [
        {
            "candidate_id": x.id,
            "agent": x.agent,
            "symbol": x.symbol,
            "strategy_id": x.strategy_id,
            "strategy_version": x.strategy_version,
            "version_status": x.version_status,
            "horizon": x.horizon,
            "side": x.side,
            "entry": x.candidate.get("entry"),
            "stop_loss": x.candidate.get("stop_loss"),
            "targets": [t.get("price") for t in x.candidate.get("targets", [])],
            "reasons": list(x.reasons)[:6],
        }
        for x in s.scalars(select(c).where(c.run_id == run_id).order_by(c.symbol).limit(100))
    ]


def _paper_trades(s: Session, run_id: str | None) -> list[dict[str, Any]]:
    """Every paper trade that came out of this session's recommendations."""
    if run_id is None:
        return []
    r, p = db.Recommendation, db.PaperTrade
    return [
        {
            "rec_id": rec.id,
            "symbol": rec.symbol,
            "strategy_id": rec.strategy_id,
            "strategy_version": rec.strategy_version,
            "agent": rec.agent,
            "published": rec.published,
            "status": rec.status,
            "entry_price": None if t is None or t.entry_price is None else str(t.entry_price),
            "exit_reason": None if t is None else t.exit_reason,
            "net_pnl": None if t is None or t.net_pnl is None else str(t.net_pnl),
        }
        for rec, t in s.execute(
            select(r, p).outerjoin(p, p.rec_id == r.id).where(r.run_id == run_id).limit(100)
        ).all()
    ]


def awaiting_approval(s: Session) -> list[dict[str, Any]]:
    """Versions that passed the backtest gates and wait for the user's paper-trading decision."""
    v = db.StrategyVersion
    return [
        {"strategy_id": x.strategy_id, "version": x.version, "agent": x.agent}
        for x in s.scalars(select(v).where(v.status == "backtested").order_by(v.strategy_id))
    ]


def _llm(s: Session, sid: str) -> dict[str, Any]:
    c = db.LlmCall
    rows = s.execute(
        select(c.model, c.status, func.count(), func.sum(c.prompt_tokens + c.completion_tokens))
        .where(c.session_id == sid)
        .group_by(c.model, c.status)
    ).all()
    return {
        "requests": sum(r[2] for r in rows),
        "limit": llm_cfg().limits.session_requests,
        "failed": sum(r[2] for r in rows if r[1] == "error"),
        "tokens": sum(int(r[3] or 0) for r in rows),
        "models": sorted({r[0] for r in rows if r[0] and r[1] == "ok"}),
    }


def summary(
    s: Session, sess: db.ResearchSession, rows: Sequence[db.ResearchStage]
) -> dict[str, Any]:
    """Counts and warnings from stored results. Written by code when the session closes."""
    ready, scan = _result(rows, "readiness"), _result(rows, "scan")
    cons, ref = _result(rows, "consensus"), _result(rows, "refresh")
    agents = [x for x in rows if x.key.startswith("agent:")]
    hyps = _hypotheses(s, sess.id)
    by: dict[str, int] = {}
    for h in hyps:
        by[h.status] = by.get(h.status, 0) + 1
    warnings = [f"{c['name']}: {c['detail']}" for c in ready.get("checks", [])
                if c["status"] != "ok" and c["name"] != "Market"]  # fmt: skip
    if ref.get("download_failed"):
        warnings.append(f"Prices: the download stopped early; {ref['stocks_current']} of "
                        f"{ref['stocks_total']} stocks are current")  # fmt: skip
    warnings += list(scan.get("problems", []))
    warnings += [f"{x.title}: {x.error or x.note}" for x in rows
                 if x.status == "failed"
                 or (x.status == "skipped" and not x.note.startswith(rs.NEEDS))]  # fmt: skip
    if cons.get("watchlist_reason"):
        warnings.append(f"Nothing sent to paper trading: {cons['watchlist_reason']}")
    return {
        "data_day": ref.get("session_day") or sess.session_day.isoformat(),
        "agents_completed": sum(x.status == "completed" for x in agents),
        "agents_total": len(agents),
        "candidates": scan.get("candidates", 0),
        "decisions": cons.get("decisions", 0),
        "published": len(cons.get("published", [])),
        "vetoed": len(cons.get("vetoed", [])),
        "agent_book": sum(bool(x.get("accepted")) for x in cons.get("agent_book", [])),
        "ideas": len(hyps),
        "ideas_by_status": by,
        "warnings": warnings[:30],
        "note": NOTE,
    }


def advisor_pack(s: Session, sid: str, market: ph.Market) -> dict[str, Any]:
    rows = _stage_rows(s, sid)
    sess = s.get(db.ResearchSession, sid)
    if sess is None:
        raise LookupError("no such session")
    keep = ("market_view", "views", "risks", "missing_data", "confidence")
    return {
        "market_phase": ph.LABEL[market.phase],
        "daily_data_up_to": market.session_day.isoformat(),
        "agents": [
            {"name": x.title, "status": x.status, "error": x.error,
             **{k: x.result.get(k) for k in keep if x.status == "completed"}}
            for x in rows if x.key.startswith("agent:")
        ],
        "decisions": [{k: v for k, v in d.items() if k not in ("decision_id", "rec_id")}
                      for d in _decisions(s, sess.run_id)[:25]],
        "risk_vetoes": [{"symbol": v.get("symbol"), "reasons": v.get("reasons")}
                        for v in _result(rows, "consensus").get("vetoed", [])][:15],
        "tests": [{"strategy_id": h.strategy_id, "version": h.version, "status": h.status,
                   "reason": h.reason, "hypothesis": h.text[:300]}
                  for h in _hypotheses(s, sid)],
        "counts": summary(s, sess, rows),
    }  # fmt: skip


def _stage_json(x: db.ResearchStage, job: db.Job | None) -> dict[str, Any]:
    running = x.status == "running" and job is not None
    return {
        "key": x.key,
        "title": x.title,
        "agent": x.agent,
        "status": x.status,
        "note": job.progress_note if running and job is not None else x.note,
        "error": x.error,
        "attempt": x.attempt,
        "started_at": _iso(x.started_at),
        "finished_at": _iso(x.finished_at),
    }


def _agent_json(x: db.ResearchStage, hyps: Sequence[db.ResearchHypothesis],
                cands: Sequence[Mapping[str, Any]], note: str) -> dict[str, Any]:  # fmt: skip
    r = dict(x.result or {}) if x.status == "completed" else {}
    mine = [h for h in hyps if h.agent == x.agent]
    return {
        "agent": x.agent,
        "name": AGENTS[x.agent].name,
        "about": AGENTS[x.agent].about,
        "status": x.status,
        "task": note,
        "error": x.error,
        "model": r.get("model", ""),
        "symbols": r.get("symbols", []),
        "sources": r.get("sources", []),
        "candidates": sum(c["agent"] == x.agent for c in cands),
        "evidence_count": r.get("evidence_count"),
        "confidence": r.get("confidence"),
        "market_view": r.get("market_view", ""),
        "views": r.get("views", []),
        "reviews": r.get("reviews", []),
        "risks": r.get("risks", []),
        "missing_data": r.get("missing_data", []),
        "checks": r.get("checks", []),
        "ideas": len(mine),
        "backtests_passed": sum(h.status == "passed" for h in mine),
        "backtests_failed": sum(h.status == "failed" for h in mine),
        "started_at": _iso(x.started_at),
        "finished_at": _iso(x.finished_at),
    }


def head(sess: db.ResearchSession, now: datetime) -> dict[str, Any]:
    window = timedelta(hours=default_cfg().retry_hours)
    return {
        "id": sess.id,
        "status": sess.status,
        "trigger": sess.trigger,
        "phase": sess.phase,
        "phase_label": ph.LABEL.get(sess.phase, sess.phase),  # type: ignore[call-overload]
        "session_day": sess.session_day.isoformat(),
        "calendar_note": sess.calendar_note,
        "progress": sess.progress,
        "run_id": sess.run_id,
        "created_at": _iso(sess.created_at),
        "started_at": _iso(sess.started_at),
        "finished_at": _iso(sess.finished_at),
        "error": sess.error,
        "summary": dict(sess.summary or {}),
        "can_cancel": sess.status in ("queued", "running"),
        "can_retry": sess.status in rs.RETRYABLE
        and sess.finished_at is not None
        and now - sess.finished_at <= window,
    }


def session(s: Session, sid: str, now: datetime) -> dict[str, Any]:
    sess = s.get(db.ResearchSession, sid)
    if sess is None:
        raise LookupError("no such session")
    rows, hyps = _stage_rows(s, sid), _hypotheses(s, sid)
    ids = [x.job_id for x in rows if x.job_id is not None]
    jobs = {j.id: j for j in s.scalars(select(db.Job).where(db.Job.id.in_(ids)))}
    cands = _candidates(s, sess.run_id)
    review, adv = _result(rows, "review"), _result(rows, "advisor")
    stages = [_stage_json(x, jobs.get(x.job_id or 0)) for x in rows]
    return {
        **head(sess, now),
        "stages": stages,
        "checks": _result(rows, "readiness").get("checks", []),
        "agents": [_agent_json(x, hyps, cands, j["note"])
                   for x, j in zip(rows, stages, strict=True) if x.key.startswith("agent:")],
        "candidates": cands,
        "decisions": _decisions(s, sess.run_id),
        "paper_trades": _paper_trades(s, sess.run_id),
        "watchlist_reason": _result(rows, "consensus").get("watchlist_reason", ""),
        "hypotheses": [
            {"id": h.id, "agent": h.agent, "kind": h.kind, "strategy_id": h.strategy_id,
             "version": h.version, "params": h.params, "text": h.text, "status": h.status,
             "reason": h.reason, "trial_no": h.trial_no, "result": h.result or None}
            for h in hyps
        ],
        "review": review or None,
        "advisor": adv or None,
        "awaiting_approval": awaiting_approval(s),
        "llm": _llm(s, sid),
        "models": _result(rows, "readiness").get("models", []),
    }  # fmt: skip


def events(s: Session, sid: str, after: int = 0, limit: int = 200) -> list[dict[str, Any]]:
    if s.get(db.ResearchSession, sid) is None:
        raise LookupError("no such session")
    e = db.ResearchEvent
    return [
        {"id": x.id, "at": _iso(x.at), "stage": x.stage, "level": x.level, "message": x.message}
        for x in s.scalars(
            select(e).where(e.session_id == sid, e.id > after).order_by(e.id).limit(limit)
        )
    ]


def history(s: Session, now: datetime, limit: int = 20) -> list[dict[str, Any]]:
    r = db.ResearchSession
    return [head(x, now) for x in s.scalars(select(r).order_by(r.created_at.desc()).limit(limit))]


def latest(s: Session, now: datetime) -> dict[str, Any] | None:
    """The running session, or the most recent one."""
    r = db.ResearchSession
    row = s.scalars(select(r).order_by(r.active.is_(True).desc(), r.created_at.desc())).first()
    return None if row is None else head(row, now)


def worker_alive(engine: Engine, now: datetime) -> bool:
    w = db.JobWorker
    with Session(engine) as s:
        last = s.scalar(select(func.max(w.heartbeat_at)).where(w.state == "running"))
    return last is not None and now - last <= WORKER_ALIVE

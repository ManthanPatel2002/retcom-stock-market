"""Multi-agent orchestration on the advisor database (docs/agents/ARCHITECTURE.md §2, §3, §8).

- ``scan``: run one agent's trading strategy versions for a horizon -> ``agent_candidates`` rows
  (levels from code; agents only review them by id).
- ``context``: the shared market context of a run (regime, event mode, support-agent notes).
- ``run_consensus`` / ``submit``: leader decisions -> recommendations (leader book) and each
  agent's own paper book; every record goes through ``store.submit`` (risk engine veto).
- ``allocation`` / ``reweight`` / ``set_status`` / ``leaderboard``: capital, weights, kill switch,
  per-agent metrics after charges.

The LLM never calls anything here except through the ``advisor`` CLI; the same functions run in
code-only mode (timers) when no Claude session is active.
"""

from __future__ import annotations

import math
import uuid
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any, Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from retcom_market.advisor import db, store
from retcom_market.advisor import perf as pf
from retcom_market.advisor.models import Candidate, RecommendationIn, Timeframe
from retcom_market.advisor.risk import RiskConfig
from retcom_market.advisor.rules import Rules
from retcom_market.agents import consensus as cons
from retcom_market.agents import lifecycle
from retcom_market.agents.catalog import meta, strategies_of
from retcom_market.agents.registry import (
    AGENTS,
    TIMEFRAME_HORIZON,
    TRADERS,
    canonical,
    is_trader,
)
from retcom_market.strategies.base import Signal, Strategy

D = Decimal
MAX_SIGNALS = 5  # per strategy version per run (the old live scanner's cap)
WEIGHT_MIN, WEIGHT_MAX, WEIGHT_STEP = D("0.05"), D("0.40"), D("0.05")
AGENT_DD_LIMIT_PCT = D(10)  # agent book drawdown that pauses the agent (ARCHITECTURE §3)
SUPPORT_CONTEXT = ("global-markets", "commodity-fx", "money-flows")


# ── scan ────────────────────────────────────────────────────────────────────────────────────────
Builder = Callable[[Signal, str], dict[str, Any]]


@dataclass
class SourceResult:
    asof: datetime | None
    signals: list[Signal] = field(default_factory=list)
    build: Builder | None = None
    coverage: dict[str, Any] = field(default_factory=dict)
    skipped: str = ""


class SignalSource(Protocol):
    """Where a strategy's signals come from: live market data, or a fixture in tests."""

    def run(self, strat: Strategy, params: Mapping[str, Decimal]) -> SourceResult: ...


def _bullish(sig: Signal) -> bool:
    if not sig.legs:
        return sig.side == "buy"
    return sig.side == "buy" and not all(k == "PE" for _, k, _, _ in sig.legs)


def run_day(s: Session, run_id: str) -> date:
    run = s.get(db.Run, run_id)
    return (run.started_at if run is not None else db.now_utc()).date()


def _turns(vs: list[lifecycle.Version], day: date) -> list[lifecycle.Version]:
    """The risk engine allows one open trade per symbol and agent, so the version scanned first
    gets a shared idea. Two paper versions take turns by day, so neither is starved of trades."""
    approved = [v for v in vs if v.status == "approved"]
    paper = [v for v in vs if v.status != "approved"]
    return approved + (paper if day.toordinal() % 2 else paper[::-1])


def scan(
    s: Session,
    source: SignalSource,
    agent: str,
    horizon: str,
    run_id: str,
    adopted: Callable[[Strategy], Mapping[str, Decimal]] | None = None,
) -> dict[str, Any]:
    """Run every trading version (approved, paper) of the agent's strategies for one horizon."""
    agent = canonical(agent)
    if agent not in TRADERS:
        raise LookupError(f"not a trader agent: {agent}")
    if s.get(db.Run, run_id) is None:
        raise LookupError("unknown run")
    out: dict[str, Any] = {
        "agent": agent,
        "horizon": horizon,
        "run_id": run_id,
        "candidates": [],
        "strategies": [],
    }
    if store.agent_paused(s, agent):
        out["paused"] = True
        return out
    for strat in strategies_of(agent, horizon):
        lifecycle.ensure_versions(s, strat, adopted(strat) if adopted else None)
        m = meta(strat)
        for v in _turns(lifecycle.trading_versions(s, strat), run_day(s, run_id)):
            info: dict[str, Any] = {
                "strategy_id": strat.id,
                "version": v.version,
                "status": v.status,
            }
            res = source.run(strat, v.params)
            if res.skipped or res.build is None or res.asof is None:
                info["skipped"] = res.skipped or "no data"
                out["strategies"].append(info)
                continue
            sigs = res.signals[:MAX_SIGNALS]
            snap = store.save_snapshot(
                s,
                kind="strategy_scan",
                source=f"agents.scan:{agent}",
                as_of=res.asof,
                payload={
                    "strategy": strat.id,
                    "version": v.version,
                    "signals": [x.symbol for x in sigs],
                    "coverage": res.coverage,
                },
                run_id=run_id,
            )
            info.update(signals=len(sigs), errors=[])
            for sig in sigs:
                try:
                    raw = dict(res.build(sig, snap))
                    raw["strategy_version"] = v.version
                    cand = Candidate.model_validate(raw)
                except (ValueError, LookupError, ArithmeticError) as e:
                    info["errors"].append(f"{sig.symbol}: {str(e)[:160]}")
                    continue
                row = db.AgentCandidate(
                    id=str(uuid.uuid4()),
                    run_id=run_id,
                    agent=agent,
                    strategy_id=strat.id,
                    strategy_version=v.version,
                    version_status=v.status,
                    horizon=m.horizon,
                    instrument_kind=m.instrument,
                    symbol=sig.symbol,
                    side=sig.side,
                    bullish=_bullish(sig),
                    candidate=cand.model_dump(mode="json"),
                    reasons=[r[:200] for r in sig.reasons],
                    knowledge=list(knowledge_of(strat)),
                    data_coverage=res.coverage,
                )
                s.add(row)
                out["candidates"].append(_cand_json(row))
            out["strategies"].append(info)
    s.flush()
    return out


def knowledge_of(strat: Strategy) -> tuple[str, ...]:
    """The knowledge files a strategy's rules come from."""
    from retcom_market.strategies.live import KNOWLEDGE

    if strat.id in KNOWLEDGE:
        return tuple(KNOWLEDGE[strat.id])
    return tuple(k.removeprefix("stock-market/") for k in AGENTS[strat.agent].knowledge)


def _cand_json(r: db.AgentCandidate) -> dict[str, Any]:
    c = r.candidate
    return {
        "candidate_id": r.id,
        "agent": r.agent,
        "strategy_id": r.strategy_id,
        "strategy_version": r.strategy_version,
        "version_status": r.version_status,
        "horizon": r.horizon,
        "instrument_kind": r.instrument_kind,
        "symbol": r.symbol,
        "side": r.side,
        "bullish": r.bullish,
        "entry": c.get("entry"),
        "stop_loss": c.get("stop_loss"),
        "targets": c.get("targets"),
        "valid_until": c.get("valid_until"),
        "legs": c.get("legs", []),
        "reasons": r.reasons,
        "data_coverage": r.data_coverage,
        "snapshot_ids": c.get("snapshot_ids", []),
    }


def candidates(s: Session, run_id: str, agent: str | None = None) -> list[db.AgentCandidate]:
    q = select(db.AgentCandidate).where(db.AgentCandidate.run_id == run_id)
    if agent:
        q = q.where(db.AgentCandidate.agent == canonical(agent))
    return list(s.scalars(q.order_by(db.AgentCandidate.created_at)))


# ── context ─────────────────────────────────────────────────────────────────────────────────────
def _latest_reports(s: Session, run_id: str) -> dict[str, dict[str, Any]]:
    rows = s.scalars(
        select(db.AgentReportRow)
        .where(db.AgentReportRow.run_id == run_id)
        .order_by(db.AgentReportRow.id)
    ).all()
    return {canonical(r.agent): r.report for r in rows}


def _run_regime(s: Session, run_id: str, now: datetime) -> store.RegimeChoice | None:
    """The regime shown to agents and recorded on decisions: the same rule as submit
    (``store.select_regime``) at the daily-bar limit; submit re-checks per timeframe."""
    from retcom_market.advisor.risk import load_risk_config

    return store.try_regime(s, run_id, Timeframe.SWING, now, load_risk_config())


def context(s: Session, run_id: str) -> dict[str, Any]:
    if s.get(db.Run, run_id) is None:
        raise LookupError("unknown run")
    choice = _run_regime(s, run_id, db.now_utc())
    reg = choice.snap if choice else None
    news = store.latest_snapshot(s, "news_check", run_id)
    reports = _latest_reports(s, run_id)
    support = {
        a: {
            "views": reports[a].get("views", []),
            "risks": reports[a].get("risks", []),
            "notes": reports[a].get("notes", ""),
            "missing_data": reports[a].get("missing_data", []),
        }
        for a in SUPPORT_CONTEXT
        if a in reports
    }
    return {
        "run_id": run_id,
        "regime": reg.payload if reg else None,
        "regime_snapshot": reg.id if reg else None,
        "regime_provenance": choice.provenance() if choice else None,
        "event_mode": str(news.payload.get("event_mode", "normal")) if news else "unknown",
        "news_snapshot": news.id if news else None,
        "support": support,
        "missing": [a for a in SUPPORT_CONTEXT if a not in reports],
        "agents": allocation(s),
    }


# ── allocation / status ─────────────────────────────────────────────────────────────────────────
def weights(s: Session) -> dict[str, Decimal]:
    w = {canonical(k): v for k, v in store.active_weights(s).items() if is_trader(canonical(k))}
    eq = (D(1) / len(TRADERS)).quantize(D("0.0001"))
    return {a: w.get(a, eq) for a in TRADERS}


def allocation(s: Session, cfg: RiskConfig | None = None) -> list[dict[str, Any]]:
    from retcom_market.advisor.risk import load_risk_config

    cfg = cfg or load_risk_config()
    w = weights(s)
    out = []
    for a in TRADERS:
        row = s.get(db.AgentStatus, a)
        cap = (cfg.capital_inr * w[a]).quantize(D("1"))
        out.append(
            {
                "agent": a,
                "name": AGENTS[a].name,
                "weight": str(w[a]),
                "capital_inr": str(cap),
                "status": row.status if row else "active",
                "status_reason": row.reason if row else "",
            }
        )
    return out


def capital_of(s: Session, agent: str, cfg: RiskConfig) -> Decimal:
    return (cfg.capital_inr * weights(s)[canonical(agent)]).quantize(D("1"))


def set_status(s: Session, agent: str, status: str, reason: str, by: str) -> dict[str, Any]:
    """Pause or resume an agent (``by`` = user / engine). ``all`` applies to every trader."""
    if status not in ("active", "paused"):
        raise ValueError("status must be active or paused")
    targets = TRADERS if agent == "all" else (canonical(agent),)
    for a in targets:
        if a not in TRADERS:
            raise LookupError(f"not a trader agent: {a}")
        row = s.get(db.AgentStatus, a) or db.AgentStatus(agent=a)
        row.status, row.reason, row.updated_by = status, reason[:300], by[:40]
        row.updated_at = db.now_utc()
        s.add(row)
        s.add(
            db.Change(
                kind="agent_status",
                target=a,
                hypothesis=reason[:1000] or status,
                before={},
                after={"status": status, "by": by},
                status="applied",
            )
        )
    s.flush()
    return {"agents": list(targets), "status": status}


# ── consensus ───────────────────────────────────────────────────────────────────────────────────
def _reviews_and_views(
    reports: Mapping[str, Mapping[str, Any]],
) -> tuple[dict[str, cons.Review], list[cons.View]]:
    reviews: dict[str, cons.Review] = {}
    views: list[cons.View] = []
    for agent, rep in reports.items():
        for c in rep.get("candidates", []) or []:
            reviews[str(c["candidate_id"])] = cons.Review(bool(c["keep"]), D(str(c["strength"])))
        for v in rep.get("views", []) or []:
            st = D(str(v["strength"]))
            signed = st if v["bias"] == "bull" else -st if v["bias"] == "bear" else D(0)
            views.append(
                cons.View(
                    agent,
                    str(v["instrument"]).upper(),
                    TIMEFRAME_HORIZON.get(str(v["horizon"]), "swing"),
                    signed,
                )
            )
    return reviews, views


def _regime_ok(
    s: Session, run_id: str, row: db.AgentCandidate, now: datetime, rcfg: RiskConfig
) -> bool:
    """Regime fit under the submit rule for the candidate's own timeframe (missing, stale or
    future-dated regime: not ok)."""
    try:
        tf = Timeframe(str(row.candidate.get("timeframe", "")))
    except ValueError:
        return False
    choice = store.try_regime(s, run_id, tf, now, rcfg)
    style = store.STRATEGY_STYLE.get(row.strategy_id)
    if choice is None or not style:
        return False
    return bool(choice.snap.payload.get("allowed_styles", {}).get(style, "no") != "no")


def run_consensus(
    s: Session,
    run_id: str,
    red_flags: Callable[[Sequence[str]], Iterable[str]] = lambda _x: (),
    cfg: cons.Config | None = None,
) -> list[db.Decision]:
    """Score every symbol x horizon of the run; replaces this run's earlier proposed decisions."""
    from retcom_market.advisor.risk import load_risk_config

    cfg = cfg or cons.load_config()
    rcfg, now = load_risk_config(), db.now_utc()
    rows = [r for r in candidates(s, run_id) if r.status == "open"]
    news = store.latest_snapshot(s, "news_check", run_id)
    mode = str(news.payload.get("event_mode", "normal")) if news else "normal"
    reviews, views = _reviews_and_views(_latest_reports(s, run_id))
    paused = [a for a in TRADERS if store.agent_paused(s, a)]
    cs = [
        cons.Cand(
            id=r.id,
            agent=r.agent,
            symbol=r.symbol,
            horizon=r.horizon,
            kind=r.instrument_kind,
            bullish=r.bullish,
            version_status=r.version_status,
            overnight_short_ok=not (
                r.instrument_kind == "equity" and r.side == "sell" and r.horizon != "intraday"
            ),
            regime_ok=_regime_ok(s, run_id, r, now, rcfg),
        )
        for r in rows
    ]
    for old in s.scalars(
        select(db.Decision).where(db.Decision.run_id == run_id, db.Decision.status == "proposed")
    ):
        s.delete(old)
    s.flush()
    out = []
    flags = set(red_flags(sorted({r.symbol for r in rows})))
    for d in cons.decide(
        cs, reviews, views, weights(s), cfg, event_mode=mode, red_flags=flags, paused_agents=paused
    ):
        row = db.Decision(
            id=str(uuid.uuid4()),
            run_id=run_id,
            symbol=d.symbol,
            horizon=d.horizon,
            votes=[
                {
                    "agent": v.agent,
                    "signed": str(v.signed),
                    "weight": str(v.weight),
                    "source": v.source,
                }
                for v in d.votes
            ],
            weights={k: str(v) for k, v in weights(s).items()},
            score=d.score,
            threshold=d.threshold,
            final=d.final,
            size_mult=d.size_mult,
            tranches=d.tranches,
            rule=d.rule,
            reason=d.reason[:600],
            candidate_id=d.candidate_id,
            status="proposed" if d.final in ("buy", "sell") else "no_trade",
            note=",".join(d.agent_book)[:300],
        )
        s.add(row)
        out.append(row)
    s.flush()
    return out


def decision_json(d: db.Decision) -> dict[str, Any]:
    return {
        "decision_id": d.id,
        "symbol": d.symbol,
        "horizon": d.horizon,
        "votes": d.votes,
        "score": str(d.score),
        "threshold": str(d.threshold),
        "final": d.final,
        "size_mult": str(d.size_mult),
        "tranches": d.tranches,
        "rule": d.rule,
        "reason": d.reason,
        "candidate_id": d.candidate_id,
        "status": d.status,
        "rec_id": d.rec_id,
    }


def _rec_in(
    row: db.AgentCandidate,
    run_id: str,
    votes: Sequence[Mapping[str, Any]],
    reg_payload: Mapping[str, Any],
    review_evidence: Sequence[str],
) -> RecommendationIn:
    cand = row.candidate
    long = cand["side"] == "buy"
    stop = cand["stop_loss"]
    reasons = list(row.reasons) + list(review_evidence)
    tech = [x[:200] for x in reasons if "fundamental" not in x and "news" not in x][:6]
    fund = [x[:200] for x in reasons if "fundamental" in x][:6]
    news = [x[:200] for x in reasons if "news" in x][:6]
    vs = [
        {
            "agent": str(v["agent"]),
            "bias": "bull" if D(str(v["signed"])) > 0 else "bear",
            "strength": str(abs(D(str(v["signed"])))),
        }
        for v in votes
        if D(str(v["signed"])) != 0
    ] or [{"agent": row.agent, "bias": "bull" if row.bullish else "bear", "strength": "0.6"}]
    return RecommendationIn.model_validate(
        {
            "run_id": run_id,
            "candidate": cand,
            "reasons": {
                "technical": tech or [f"{row.strategy_id} rules met"],
                "fundamental": fund,
                "news": news,
            },
            "knowledge_used": list(row.knowledge)
            or ["knowledge/20-recommendation-playbooks/recommendation-framework.md"],
            "invalidation": {
                "text": f"exit if price closes {'below' if long else 'above'} the stop {stop}",
                "rule": f"{'CLOSE_BELOW' if long else 'CLOSE_ABOVE'}({stop})",
            },
            "votes": vs,
            "regime": {k: str(v)[:60] for k, v in reg_payload.items() if not isinstance(v, dict)},
            "news_check": f"NEWS-CHECK ran for run {run_id}",
        }
    )


def submit(
    s: Session,
    run_id: str,
    cfg: RiskConfig,
    rules: Rules,
    now: datetime,
    drops: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Publish proposed decisions (leader book) and file every kept candidate in its agent's own
    paper book. ``drops``: decision id -> reason (the leader may drop, never add)."""
    drops = dict(drops or {})
    choice = store.try_regime(s, run_id, Timeframe.SWING, now, cfg)
    reg_payload = choice.snap.payload if choice else {}
    reports = _latest_reports(s, run_id)
    evidence = {
        str(c["candidate_id"]): [str(x) for x in c.get("evidence", [])][:3]
        for rep in reports.values()
        for c in rep.get("candidates", []) or []
    }
    rows = {r.id: r for r in candidates(s, run_id)}
    summary: dict[str, Any] = {
        "published": [],
        "vetoed": [],
        "dropped": [],
        "agent_book": [],
        "errors": [],
    }
    published_cands: set[str] = set()
    decisions = list(s.scalars(select(db.Decision).where(db.Decision.run_id == run_id)))
    for d in decisions:
        if d.status != "proposed":
            continue
        if d.id in drops:
            d.status, d.note = "dropped", f"leader: {drops[d.id]}"[:300]
            summary["dropped"].append({"decision_id": d.id, "reason": drops[d.id]})
            continue
        row = rows.get(d.candidate_id or "")
        if row is None:
            d.status = "no_trade"
            continue
        owner = store.Owner(
            row.agent,
            row.horizon,
            row.instrument_kind,
            capital_of(s, row.agent, cfg),
            True,
            d.id,
            d.size_mult,
        )
        try:
            res = store.submit(
                s,
                _rec_in(row, run_id, d.votes, reg_payload, evidence.get(row.id, [])),
                cfg,
                rules,
                now,
                owner,
                source="agents.consensus",
            )
        except (ValueError, LookupError) as e:
            summary["errors"].append(f"{d.symbol}: {str(e)[:160]}")
            d.status = "vetoed"
            continue
        if res.get("accepted"):
            d.status, d.rec_id = "published", str(res["id"])
            published_cands.add(row.id)
            summary["published"].append(
                {"decision_id": d.id, "rec_id": res["id"], "symbol": d.symbol, "agent": row.agent}
            )
        else:
            d.status = "vetoed" if res.get("verdict") == "vetoed" else "not_published"
            summary["vetoed"].append(
                {"decision_id": d.id, "symbol": d.symbol, "reasons": res.get("reasons", [])}
            )
    # agent books: every kept candidate not already published, sized on its own sub-account
    for d in decisions:
        for cid in [x for x in (d.note or "").split(",") if x]:
            row = rows.get(cid)
            if row is None or cid in published_cands or row.status != "open":
                continue
            owner = store.Owner(
                row.agent,
                row.horizon,
                row.instrument_kind,
                capital_of(s, row.agent, cfg),
                False,
                d.id,
            )
            try:
                res = store.submit(
                    s,
                    _rec_in(row, run_id, [], reg_payload, evidence.get(row.id, [])),
                    cfg,
                    rules,
                    now,
                    owner,
                    source="agents.consensus",
                )
            except (ValueError, LookupError) as e:
                summary["errors"].append(f"{row.symbol} ({row.agent}): {str(e)[:160]}")
                continue
            summary["agent_book"].append(
                {
                    "candidate_id": cid,
                    "agent": row.agent,
                    "accepted": bool(res.get("accepted")),
                    "reasons": res.get("reasons", []),
                }
            )
            row.status = "decided"
    for cid in published_cands:
        rows[cid].status = "decided"
    s.flush()
    return summary


# ── metrics, leaderboard, reweight ──────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class BookRow:
    agent: str
    horizon: str
    published: bool
    exit_at: datetime
    net_pnl: Decimal
    r: Decimal


def closed_book(s: Session, since: datetime) -> list[BookRow]:
    rows = s.execute(
        select(
            db.Recommendation.agent,
            db.Recommendation.horizon,
            db.Recommendation.published,
            db.PaperTrade.exit_at,
            db.PaperTrade.net_pnl,
            db.PaperTrade.r_multiple,
        )
        .join(db.PaperTrade, db.PaperTrade.rec_id == db.Recommendation.id)
        .where(
            db.PaperTrade.net_pnl.is_not(None),
            db.PaperTrade.r_multiple.is_not(None),
            db.PaperTrade.exit_at >= since,
            db.Recommendation.agent != "",
        )
        .order_by(db.PaperTrade.exit_at)
    ).all()
    return [
        BookRow(a, h, bool(p), at, n, r)
        for a, h, p, at, n, r in rows
        if at is not None and n is not None and r is not None
    ]


def rank_score(m: pf.Metrics) -> Decimal | None:
    """Expectancy R x sqrt(n): rewards an edge that holds over more trades (not raw P&L)."""
    if m.expectancy_r is None or m.n == 0:
        return None
    return (m.expectancy_r * D(str(math.sqrt(m.n)))).quantize(D("0.001"))


def leaderboard(s: Session, window_days: int, now: datetime | None = None) -> dict[str, Any]:
    now = now or db.now_utc()
    rows = closed_book(s, now - timedelta(days=window_days))
    items = []
    for a in TRADERS:
        mine = [r for r in rows if r.agent == a]
        agent_m = pf.metrics([pf.Outcome(a, r.net_pnl, r.r) for r in mine])
        leader_m = pf.metrics([pf.Outcome(a, r.net_pnl, r.r) for r in mine if r.published])
        styles = {
            h: pf.metrics([pf.Outcome(h, r.net_pnl, r.r) for r in mine if r.horizon == h]).as_dict()
            for h in AGENTS[a].horizons
        }
        items.append(
            {
                "agent": a,
                "name": AGENTS[a].name,
                "agent_book": agent_m.as_dict(),
                "leader_book": leader_m.as_dict(),
                "by_horizon": styles,
                "rank_score": str(rank_score(agent_m)) if rank_score(agent_m) is not None else None,
                "enough_trades": agent_m.n >= pf.MIN_SAMPLE,
            }
        )
    items.sort(key=lambda x: (x["rank_score"] is None, -D(str(x["rank_score"] or 0))))
    return {
        "as_of": now.isoformat(),
        "window_days": window_days,
        "items": items,
        "note": "Net of charges and slippage; agent book = all risk-passed candidates, "
        "leader book = published only. Rank = expectancy R x sqrt(n).",
    }


def propose_weights(
    current: Mapping[str, Decimal], metrics: Mapping[str, pf.Metrics]
) -> dict[str, Decimal]:
    """Target weight ∝ max(expectancy R x sqrt(n), 0), shrunk to equal weight by n/30, bounded
    0.05-0.40, moved at most 0.05 from the current weight, renormalised to 1."""
    eq = D(1) / len(TRADERS)
    raw: dict[str, Decimal] = {}
    for a in TRADERS:
        m = metrics.get(a)
        sc = rank_score(m) if m else None
        raw[a] = max(sc, D(0)) if sc is not None else D(0)
    total = sum(raw.values(), D(0))
    out: dict[str, Decimal] = {}
    for a in TRADERS:
        m = metrics.get(a)
        n = m.n if m else 0
        target = raw[a] / total if total > 0 else eq
        k = min(D(n) / pf.MIN_SAMPLE, D(1))
        target = eq + (target - eq) * k
        cur = current.get(a, eq)
        target = min(max(target, cur - WEIGHT_STEP), cur + WEIGHT_STEP)
        out[a] = min(max(target, WEIGHT_MIN), WEIGHT_MAX)
    norm = sum(out.values(), D(0))
    return {a: (v / norm).quantize(D("0.0001")) for a, v in out.items()}


def reweight(
    s: Session, *, apply: bool, by: str, now: datetime | None = None, window_days: int = 30
) -> dict[str, Any]:
    now = now or db.now_utc()
    rows = closed_book(s, now - timedelta(days=window_days))
    ms = {
        a: pf.metrics([pf.Outcome(a, r.net_pnl, r.r) for r in rows if r.agent == a])
        for a in TRADERS
    }
    cur = weights(s)
    new = propose_weights(cur, ms)
    out: dict[str, Any] = {
        "current": {k: str(v) for k, v in cur.items()},
        "proposed": {k: str(v) for k, v in new.items()},
        "samples": {a: m.n for a, m in ms.items()},
        "applied": False,
    }
    if apply:
        last = s.scalars(select(db.AgentWeights).order_by(db.AgentWeights.version.desc())).first()
        for row in s.scalars(select(db.AgentWeights).where(db.AgentWeights.status == "active")):
            row.status = "retired"
        s.add(
            db.AgentWeights(
                version=(last.version if last else 0) + 1,
                status="active",
                weights={k: str(v) for k, v in new.items()},
                metrics={a: m.as_dict() for a, m in ms.items()},
            )
        )
        s.add(
            db.Change(
                kind="agent_weights",
                target="all-traders",
                hypothesis=f"weekly reweight ({window_days}d paper book) by {by}",
                before=out["current"],
                after=out["proposed"],
                status="applied",
            )
        )
        s.flush()
        out["applied"] = True
    return out


def drawdown_guard(s: Session, cfg: RiskConfig, now: datetime | None = None) -> list[str]:
    """Pause any agent whose own book is down AGENT_DD_LIMIT_PCT from its peak (engine action)."""
    now = now or db.now_utc()
    paused = []
    for a in TRADERS:
        if store.agent_paused(s, a):
            continue
        acfg = cfg.model_copy(update={"capital_inr": capital_of(s, a, cfg)})
        st = store.portfolio_state(s, acfg, now, agent=a)
        if st.peak_equity_inr > 0:
            dd = (st.peak_equity_inr - st.equity_inr) / st.peak_equity_inr * 100
            if dd >= AGENT_DD_LIMIT_PCT:
                set_status(
                    s,
                    a,
                    "paused",
                    f"agent book drawdown {dd:.1f}% >= {AGENT_DD_LIMIT_PCT}%",
                    "engine",
                )
                paused.append(a)
    return paused

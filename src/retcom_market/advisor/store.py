"""Persistence and the recommendation pipeline (submit = validate -> risk -> confidence -> store).

Regime and event mode are read from this run's stored snapshots (never trusted from agent input).
"""

from __future__ import annotations

import hashlib
import json
import logging
import secrets
import uuid
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any, Literal
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from retcom_market import fundamentals as fe
from retcom_market.advisor import confidence as conf
from retcom_market.advisor import db, notify
from retcom_market.advisor import perf as pf
from retcom_market.advisor.models import (
    AgentReport,
    RecommendationIn,
    Timeframe,
    instrument_id,
    utc_now,
)
from retcom_market.advisor.regime import Fit, fit_value
from retcom_market.advisor.risk import OpenRisk, PortfolioState, RiskConfig, evaluate
from retcom_market.advisor.rules import Rules
from retcom_market.advisor.settings import PROJECT_ROOT, get_settings
from retcom_market.agents.lineage import agent_lineage
from retcom_market.agents.registry import LEADER, canonical
from retcom_market.sim import SIM_VERSION

log = logging.getLogger("retcom.advisor")
IST = ZoneInfo("Asia/Kolkata")
OPEN = ("proposed", "open", "partial")
STRATEGY_STYLE = {
    "swing_s1_pullback": "mean_reversion_long",
    "swing_s2_breakout": "long_breakout",
    "lt_p3_quality": "long_term_add",
    "intraday_i1_orb": "long_breakout",
    "opt_bull_debit_spread": "option_buy",
    "opt_bear_debit_spread": "option_buy",
    # 5-style library (strategies/PLAN-5-STYLES.md)
    "swing_ft": "long_breakout",
    "longterm_ft": "long_term_add",
    "intraday_news": "long_breakout",
    "options_intraday": "option_buy",
    "options_weekly": "option_buy",
    # per-agent strategies (strategies/agent_templates.py)
    "tech_orb": "long_breakout",
    "tech_pullback": "mean_reversion_long",
    "tech_52wk_breakout": "long_breakout",
    "tech_trend_hold": "long_term_add",
    "fund_results_day": "long_breakout",
    "fund_earnings_accel": "long_breakout",
    "fund_quality_value": "long_term_add",
    "news_results_drift": "long_breakout",
    "news_rerating_hold": "long_term_add",
    "ft_quality_orb": "long_breakout",
}


def database_url() -> tuple[str, str]:
    s = get_settings()
    for v in (s.advisor_database_url, s.database_url):
        if v is not None:
            return v.get_secret_value(), "postgresql"
    path = s.advisor_data_dir / "advisor-dev.sqlite"
    path.parent.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{path}", "sqlite-dev"


@contextmanager
def session_scope(url: str | None = None) -> Iterator[Session]:
    u = url or database_url()[0]
    eng = db.make_engine(u)
    if eng.dialect.name == "sqlite":
        db.create_all_sqlite(eng)
    try:
        with db.make_session_factory(eng)() as s:
            yield s
            s.commit()
    finally:
        eng.dispose()


def new_run(s: Session, run_type: str, now: datetime | None = None) -> str:
    now = now or utc_now()
    rid = f"{now:%Y%m%d-%H%M}-{run_type}-{secrets.token_hex(3)}"
    s.add(db.Run(id=rid, type=run_type, started_at=now))
    s.flush()
    notify.publish(
        notify.AGENT,
        {"type": "run", "kind": "run_running", "run_id": rid, "text": f"{run_type} run started"},
    )
    return rid


def finish_run(s: Session, run_id: str, status: str = "ok", notes: str = "") -> None:
    r = s.get(db.Run, run_id)
    if r is None:
        raise LookupError("unknown run")
    r.finished_at, r.status, r.notes = utc_now(), status, notes[:2000]
    notify.publish(
        notify.AGENT,
        {
            "type": "run",
            "kind": "run_" + status,
            "run_id": run_id,
            "text": f"{r.type} run {status}",
        },
    )


def save_snapshot(
    s: Session,
    *,
    kind: str,
    source: str,
    as_of: datetime,
    payload: dict[str, Any],
    run_id: str | None = None,
    available_at: datetime | None = None,
) -> str:
    blob = json.dumps(payload, sort_keys=True, default=str).encode()
    digest = hashlib.sha256(blob).hexdigest()
    # id is per run: identical data fetched by two runs must stay linked to each run
    sid_hash = hashlib.sha256(f"{run_id or '-'}|{digest}".encode()).hexdigest()
    sid = f"{kind}-{as_of:%Y%m%d%H%M}-{sid_hash[:10]}"
    if s.get(db.Snapshot, sid) is None:
        s.add(
            db.Snapshot(
                id=sid,
                run_id=run_id,
                kind=kind,
                source=source,
                as_of=as_of,
                available_at=available_at or utc_now(),
                payload=json.loads(blob),
                checksum=digest,
            )
        )
        s.flush()
    return sid


def latest_snapshot(s: Session, kind: str, run_id: str | None = None) -> db.Snapshot | None:
    q = select(db.Snapshot).where(db.Snapshot.kind == kind)
    if run_id:
        q = q.where(db.Snapshot.run_id == run_id)
    return s.scalars(q.order_by(db.Snapshot.created_at.desc()).limit(1)).first()


FUTURE_TOLERANCE = timedelta(minutes=5)  # clock skew allowed on snapshot and candidate times
REGIME_REQUIRED = ("trend", "allowed_styles")


@dataclass(frozen=True)
class RegimeChoice:
    """The regime snapshot a recommendation was judged on, and why it was allowed (P-7)."""

    snap: db.Snapshot
    source: Literal["same_run", "other_run"]
    age_s: int
    max_age_hours: int

    def provenance(self) -> dict[str, Any]:
        return {
            "snapshot_id": self.snap.id,
            "source": self.source,
            "run_id": self.snap.run_id,
            "as_of": self.snap.as_of.astimezone(UTC).isoformat(),
            "bar_date": (self.snap.payload or {}).get("nifty_bar_date"),
            "age_s": self.age_s,
            "max_age_hours": self.max_age_hours,
            "checksum": self.snap.checksum,
        }


def regime_problem(
    snap: db.Snapshot, timeframe: Timeframe, now: datetime, cfg: RiskConfig
) -> str | None:
    """Why ``snap`` cannot back a ``timeframe`` decision at ``now`` (None: it can)."""
    p = snap.payload or {}
    if any(k not in p for k in REGIME_REQUIRED) or not isinstance(p["allowed_styles"], dict):
        return "is incomplete (needs trend and allowed_styles)"
    if not p["allowed_styles"]:
        return "is incomplete (no allowed styles)"
    if p.get("trend") == "unknown" and p.get("vol", "unknown") == "unknown":
        return "has no market data (trend and volatility unknown): missing, not neutral"
    if snap.as_of > now + FUTURE_TOLERANCE:
        return "is dated in the future"
    limit = cfg.max_regime_age_hours[timeframe]
    if now - snap.as_of > timedelta(hours=limit):
        return f"is older than {limit} h for {timeframe.value} (stale)"
    if (
        timeframe is Timeframe.INTRADAY
        and snap.as_of.astimezone(IST).date() != now.astimezone(IST).date()
    ):
        return "is from another session (intraday needs today's regime)"
    return None


def select_regime(
    s: Session, run_id: str, timeframe: Timeframe, now: datetime, cfg: RiskConfig
) -> RegimeChoice:
    """The run's own latest regime snapshot; only when the run has none, the latest snapshot of
    any run, under the same checks. A run whose own snapshot fails is refused: it never borrows
    another run's. Raises ``SubmitError`` (missing, incomplete, stale, future-dated)."""
    snap = latest_snapshot(s, "regime", run_id)
    source: Literal["same_run", "other_run"] = "same_run"
    if snap is None:
        snap, source = latest_snapshot(s, "regime"), "other_run"
    if snap is None:
        raise SubmitError("no regime snapshot: run `advisor regime --run <run_id>` first")
    why = regime_problem(snap, timeframe, now, cfg)
    if why:
        raise SubmitError(f"regime snapshot {snap.id} ({source}) {why}")
    age = int((now - snap.as_of).total_seconds())
    return RegimeChoice(snap, source, age, cfg.max_regime_age_hours[timeframe])


def try_regime(
    s: Session, run_id: str, timeframe: Timeframe, now: datetime, cfg: RiskConfig
) -> RegimeChoice | None:
    try:
        return select_regime(s, run_id, timeframe, now, cfg)
    except SubmitError:
        return None


KNOWLEDGE_DIR = PROJECT_ROOT / "knowledge"


def check_knowledge(refs: Iterator[str] | tuple[str, ...] | list[str]) -> None:
    """Every cited knowledge file must exist (no placeholders, no paths outside knowledge/)."""
    for ref in refs:
        rel = ref.split("#", 1)[0].removeprefix("stock-market/")
        path = (PROJECT_ROOT / rel).resolve()
        if not rel.startswith("knowledge/") or not path.is_relative_to(KNOWLEDGE_DIR):
            raise LookupError(f"knowledge reference must be a knowledge/ file: {ref}")
        if not path.is_file():
            raise LookupError(f"knowledge file not found: {ref}")


def save_report(s: Session, rep: AgentReport, now: datetime | None = None) -> int:
    run = s.get(db.Run, rep.run_id)
    if run is None:
        raise LookupError("unknown run")
    now = now or utc_now()
    if rep.as_of > now + timedelta(minutes=5):
        raise LookupError(
            f"as_of is in the future ({rep.as_of.isoformat()}); use UTC or a +05:30 offset"
        )
    check_knowledge(rep.knowledge_used)
    for sid in {x for v in rep.views for x in v.snapshot_ids}:
        if s.get(db.Snapshot, sid) is None:
            raise LookupError(f"unknown snapshot id: {sid}")
    for cr in rep.candidates:
        cand = s.get(db.AgentCandidate, cr.candidate_id)
        if cand is None or cand.run_id != rep.run_id or cand.agent != canonical(rep.agent):
            raise LookupError(f"candidate {cr.candidate_id} is not this agent's in this run")
    row = db.AgentReportRow(run_id=rep.run_id, agent=rep.agent, report=rep.model_dump(mode="json"))
    s.add(row)
    for v in rep.views:
        s.add(
            db.AgentViewRow(
                run_id=rep.run_id,
                agent=rep.agent,
                instrument=v.instrument,
                bias=v.bias.value,
                strength=v.strength,
                horizon=v.horizon.value,
            )
        )
    s.flush()
    return row.id


def _closed_outcomes(s: Session, where: Any = None) -> list[pf.Outcome]:
    q = (
        select(db.Recommendation.strategy_id, db.PaperTrade.net_pnl, db.PaperTrade.r_multiple)
        .join(db.PaperTrade, db.PaperTrade.rec_id == db.Recommendation.id)
        .where(db.PaperTrade.net_pnl.is_not(None), db.PaperTrade.r_multiple.is_not(None))
    )
    if where is not None:
        q = q.where(where)
    return [
        pf.Outcome(sid, pnl, r)
        for sid, pnl, r in s.execute(q).all()
        if pnl is not None and r is not None
    ]


def closed_outcomes(s: Session, where: Any = None) -> list[pf.Outcome]:
    """Closed paper outcomes (net P&L, R), grouped by strategy id. Public for the API."""
    return _closed_outcomes(s, where)


@dataclass(frozen=True)
class Owner:
    """Who a recommendation belongs to (docs/agents/ARCHITECTURE.md §3, §8).

    ``published`` = leader book (shown as a recommendation, sized on the leader portfolio and also
    checked against the agent's own budget); otherwise it goes to the agent's own paper book only,
    sized and limited on the agent sub-account (``capital_inr``)."""

    agent: str
    horizon: str
    instrument_kind: str
    capital_inr: Decimal
    published: bool = True
    decision_id: str | None = None
    size_mult: Decimal = Decimal(1)


def _book_filter(agent: str | None, published_only: bool) -> list[Any]:
    conds: list[Any] = []
    if agent is not None:
        conds.append(db.Recommendation.agent == agent)
    if published_only:
        conds.append(db.Recommendation.published.is_(True))
    return conds


def _hash(text: str) -> str:
    return "sha256:" + hashlib.sha256(text.encode()).hexdigest()[:16]


def _checksums(s: Session, ids: Sequence[str]) -> dict[str, str]:
    """``{snapshot id: payload checksum}``: proves later that a snapshot was not changed."""
    out: dict[str, str] = {}
    for sid in dict.fromkeys(ids):
        snap = s.get(db.Snapshot, sid)
        if snap is not None:
            out[sid] = snap.checksum
    return out


def _vix(reg: db.Snapshot | None) -> Decimal | None:
    if reg is None or reg.payload.get("vix") in (None, "n/a"):
        return None
    return Decimal(str(reg.payload["vix"]))


def portfolio_state(
    s: Session,
    cfg: RiskConfig,
    now: datetime,
    *,
    agent: str | None = None,
    published_only: bool = False,
) -> PortfolioState:
    """Risk state of one book: everything (legacy), the leader book (``published_only``) or one
    agent's own book (``agent``); equity starts from ``cfg.capital_inr``."""
    conds = _book_filter(agent, published_only)
    outs = list(
        s.execute(
            select(db.PaperTrade.exit_at, db.PaperTrade.net_pnl)
            .join(db.Recommendation, db.Recommendation.id == db.PaperTrade.rec_id)
            .where(db.PaperTrade.net_pnl.is_not(None), *conds)
            .order_by(db.PaperTrade.exit_at)
        ).all()
    )
    equity = peak = cfg.capital_inr
    day = week = Decimal(0)
    streak = 0
    today_ist = now.astimezone(IST).date()
    week_start = today_ist - timedelta(days=today_ist.weekday())
    for at, pnl in outs:
        if pnl is None or at is None:
            continue
        equity += pnl
        peak = max(peak, equity)
        d = at.astimezone(IST).date()
        if d == today_ist:
            day += pnl
        if d >= week_start:
            week += pnl
        streak = streak + 1 if pnl < 0 else 0
    open_rows = s.scalars(
        select(db.Recommendation).where(db.Recommendation.status.in_(OPEN), *conds)
    ).all()
    open_loss = _open_mtm_loss(s, open_rows, cfg, now)
    opens = tuple(
        OpenRisk(
            r.symbol,
            str(r.record["candidate"]["instrument"].get("sector", "unknown")),
            r.risk_inr,
            Timeframe(r.timeframe),
        )
        for r in open_rows
    )
    vix = _vix(latest_snapshot(s, "regime"))  # display only; submit uses its own regime
    paused = frozenset(
        sid
        for sid in STRATEGY_STYLE
        if (m := pf.metrics([o for o in _closed_outcomes(s) if o.group == sid][-30:])).n >= 30
        and m.expectancy_r is not None
        and m.expectancy_r < 0
    )
    return PortfolioState(
        equity, peak, opens, day, week, streak, vix, "normal", paused, open_mtm_loss_inr=open_loss
    )


def _open_mtm_loss(
    s: Session, open_rows: Sequence[db.Recommendation], cfg: RiskConfig, now: datetime
) -> Decimal:
    """Loss of the book's filled, still-open trades if closed now, charges included (<= 0).

    Conservative on purpose: open gains never offset losses, and a trade whose mark is missing
    or older than ``cfg.mark_max_age_hours`` counts as stopped out (risk to stop + est. costs)."""
    total = Decimal(0)
    max_age = timedelta(hours=cfg.mark_max_age_hours)
    for r in open_rows:
        pt = s.get(db.PaperTrade, r.id)
        if pt is None or pt.entry_at is None or pt.qty_open <= 0:
            continue  # entry not filled: nothing at risk yet
        fresh = pt.mark_pnl is not None and pt.mark_at is not None and now - pt.mark_at <= max_age
        pnl = pt.mark_pnl if fresh and pt.mark_pnl is not None else -(r.risk_inr + r.costs_est_inr)
        total += min(pnl, Decimal(0))
    return total


def active_weights(s: Session) -> dict[str, Decimal]:
    row = s.scalars(select(db.AgentWeights).where(db.AgentWeights.status == "active")).first()
    return {k: Decimal(v) for k, v in row.weights.items()} if row else {}


def _notify_veto(symbol: str, reasons: list[str]) -> None:
    notify.publish(
        notify.AGENT,
        {
            "type": "veto",
            "kind": "veto",
            "symbol": symbol,
            "text": "Risk guard blocked: " + ", ".join(reasons[:3]),
        },
    )


class SubmitError(ValueError):
    pass


# Version of the stored recommendation record (record["schema_version"], computed.provenance).
# Bump on any change to the record's meaning; readers treat older records as having no provenance.
REC_SCHEMA_VERSION = "rec.v1"
SOURCES = frozenset({"agents.consensus", "strategies.scan", "advisor.cli", "direct"})


def idempotency_key(rec: RecommendationIn, book: str, agent: str, decision_id: str | None) -> str:
    """Same run + same book + same trade terms = the same recommendation (retries never
    duplicate it). Built from the validated input, so it is deterministic."""
    c = rec.candidate
    core = {
        "run": rec.run_id,
        "book": book,
        "agent": agent,
        "decision": decision_id,
        "strategy": [c.strategy_id, c.strategy_version],
        "instrument": instrument_id(c.instrument),
        "side": c.side.value,
        "entry": [c.entry_type, str(c.entry), str(c.stop_loss)],
        "targets": [[str(t.price), t.pct_qty] for t in c.targets],
        "legs": [leg.model_dump(mode="json") for leg in c.legs],
        "valid_until": c.valid_until.isoformat(),
    }
    raw = json.dumps(core, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()[:24]


def _existing(
    s: Session, rec: RecommendationIn, published: bool, agent: str, key: str
) -> db.Recommendation | None:
    c = rec.candidate
    rows = s.scalars(
        select(db.Recommendation).where(
            db.Recommendation.run_id == rec.run_id,
            db.Recommendation.strategy_id == c.strategy_id,
            db.Recommendation.symbol == c.instrument.symbol,
            db.Recommendation.published.is_(published),
            db.Recommendation.agent == agent,
        )
    )
    for r in rows:
        prov = ((r.record or {}).get("computed") or {}).get("provenance") or {}
        if prov.get("idempotency_key") == key:
            return r
    return None


def _veto(s: Session, rec: RecommendationIn, reasons: list[str], notify_user: bool) -> None:
    c = rec.candidate
    s.add(
        db.Veto(
            run_id=rec.run_id,
            symbol=c.instrument.symbol,
            strategy_id=c.strategy_id,
            reasons=reasons,
            candidate=c.model_dump(mode="json"),
        )
    )
    s.flush()
    if notify_user:
        _notify_veto(c.instrument.symbol, reasons)


def agent_paused(s: Session, agent: str) -> bool:
    row = s.get(db.AgentStatus, agent)
    return bool(row and row.status == "paused")


def submit(
    s: Session,
    rec: RecommendationIn,
    cfg: RiskConfig,
    rules: Rules,
    now: datetime,
    owner: Owner | None = None,
    *,
    source: str = "direct",
) -> dict[str, Any]:
    """The one write path for every recommendation: nothing else creates
    ``advisor.recommendations`` rows. Stages, in order (docs/RECOMMENDATION_PIPELINE.md):

    contract + freshness -> context snapshots -> idempotency -> lifecycle eligibility ->
    publication policy -> agent pause -> portfolio risk (leader and/or agent book) -> regime fit
    -> backtest evidence -> confidence -> store with provenance.

    Publication: only a consensus decision (``owner.published`` with a ``decision_id``) for a
    *validated* (approved) strategy version reaches the leader book. Everything else, including
    ``owner`` None (``strategies scan``, ``advisor rec submit``), is stored unpublished and is
    sized on the whole-portfolio book. A recommendation is an idea, never an executable order."""
    if source not in SOURCES:
        raise SubmitError(f"unknown source: {source}")
    c = rec.candidate
    run = s.get(db.Run, rec.run_id)
    if run is None:
        raise SubmitError("unknown run_id")
    try:
        check_knowledge(rec.knowledge_used)
    except LookupError as exc:
        raise SubmitError(str(exc)) from exc
    for sid in c.snapshot_ids:
        if s.get(db.Snapshot, sid) is None:
            raise SubmitError(f"unknown snapshot id: {sid}")
    if c.valid_until <= now:
        raise SubmitError("valid_until is in the past")
    max_age = timedelta(hours=cfg.max_data_age_hours[c.timeframe])
    if c.as_of > now + FUTURE_TOLERANCE:
        raise SubmitError("candidate data time is in the future")
    if (now - c.as_of) > max_age:
        raise SubmitError(
            f"candidate data older than {cfg.max_data_age_hours[c.timeframe]} h "
            f"for {c.timeframe.value} (stale)"
        )
    regime = select_regime(s, rec.run_id, c.timeframe, now, cfg)
    reg = regime.snap
    news = latest_snapshot(s, "news_check", rec.run_id)
    if news is None:
        raise SubmitError("no news check for this run: run `advisor news-check` first")
    consensus = owner is not None and owner.published
    if consensus and not (owner and owner.decision_id):
        raise SubmitError("the leader book needs a consensus decision id")
    book = "leader" if consensus else ("agent" if owner is not None else "direct")
    agent = owner.agent if owner else ""
    key = idempotency_key(rec, book, agent, owner.decision_id if owner else None)
    dup = _existing(s, rec, consensus, agent, key)
    if dup is not None:
        return {
            "accepted": True,
            "duplicate": True,
            "id": dup.id,
            "verdict": str(((dup.record or {}).get("computed") or {}).get("verdict", "")),
            "book": "leader" if dup.published else "agent",
        }
    # Lifecycle: only approved versions are validated; unvalidated paper versions trade only if the
    # policy allows it; suspended/retired/untested versions never trade (agents/lifecycle.py).
    from retcom_market.agents.lifecycle import trade_eligibility

    elig = trade_eligibility(s, c.strategy_id, c.strategy_version)
    if not elig.allowed:
        _veto(s, rec, [elig.reason], consensus)
        return {"accepted": False, "verdict": "vetoed", "reasons": [elig.reason]}
    if consensus and elig.validation != "validated":
        # consensus already skips unvalidated versions; this guards a status change in between
        reason = "LIFECYCLE_NOT_VALIDATED_FOR_LEADER_BOOK"
        _veto(s, rec, [reason], True)
        return {"accepted": False, "verdict": "vetoed", "reasons": [reason]}
    published = consensus
    agent_cfg = (
        cfg.model_copy(
            update={
                "capital_inr": owner.capital_inr,
                "risk_per_trade_pct": cfg.risk_per_trade_pct * owner.size_mult,
            }
        )
        if owner is not None
        else cfg
    )
    if owner is not None and agent_paused(s, owner.agent):
        _veto(s, rec, ["AGENT_PAUSED"], published)
        return {"accepted": False, "verdict": "vetoed", "reasons": ["AGENT_PAUSED"]}
    if owner is None:
        st = portfolio_state(s, cfg, now)
    elif published:
        cfg = cfg.model_copy(
            update={"risk_per_trade_pct": cfg.risk_per_trade_pct * owner.size_mult}
        )
        st = portfolio_state(s, cfg, now, published_only=True)
    else:
        cfg = agent_cfg
        st = portfolio_state(s, cfg, now, agent=owner.agent)
    mode = str(news.payload.get("event_mode", "normal"))
    # replace() keeps every other field (open MTM loss included); only the event mode and the
    # VIX change: the VIX is the one of the regime this decision is judged on (P-7)
    st = replace(
        st,
        event_mode=mode if mode in ("normal", "caution", "no_new_trades") else "normal",  # type: ignore[arg-type]
        india_vix=_vix(reg),
    )
    decision = evaluate(c, st, cfg, rules, today=now.date())
    if decision.verdict != "vetoed" and owner is not None and published:
        # the leader's trade must also fit the owner agent's own budget
        ast = portfolio_state(s, agent_cfg, now, agent=owner.agent)
        ast = replace(ast, event_mode=st.event_mode, india_vix=st.india_vix)
        ad = evaluate(c, ast, agent_cfg, rules, today=now.date())
        if ad.verdict == "vetoed":
            reasons = ["AGENT_BUDGET:" + x for x in ad.reasons]
            _veto(s, rec, reasons, True)
            return {"accepted": False, "verdict": "vetoed", "reasons": reasons}
    if decision.verdict == "vetoed":
        s.add(
            db.Veto(
                run_id=rec.run_id,
                symbol=c.instrument.symbol,
                strategy_id=c.strategy_id,
                reasons=decision.reasons,
                candidate=c.model_dump(mode="json"),
            )
        )
        s.flush()
        _notify_veto(c.instrument.symbol, decision.reasons)
        return {"accepted": False, "verdict": "vetoed", "reasons": decision.reasons}
    style = STRATEGY_STYLE.get(c.strategy_id)
    allowed: dict[str, Fit] = reg.payload.get("allowed_styles", {})
    fit = allowed.get(style, "no") if style else "no"
    if fit == "no":
        s.add(
            db.Veto(
                run_id=rec.run_id,
                symbol=c.instrument.symbol,
                strategy_id=c.strategy_id,
                reasons=["REGIME_NOT_ALLOWED"],
                candidate=c.model_dump(mode="json"),
            )
        )
        s.flush()
        _notify_veto(c.instrument.symbol, ["REGIME_NOT_ALLOWED"])
        return {"accepted": False, "verdict": "vetoed", "reasons": ["REGIME_NOT_ALLOWED"]}
    hist = pf.metrics([o for o in _closed_outcomes(s) if o.group == c.strategy_id])
    ev_exp, ev_n, ev_src = hist.expectancy_r, hist.n, "paper"
    # evidence: the approved version's metrics, else the newest backtested version's
    bt_row = s.scalars(
        select(db.StrategyVersion)
        .where(
            db.StrategyVersion.strategy_id == c.strategy_id,
            db.StrategyVersion.status.in_(("approved", "backtested")),
        )
        .order_by(
            (db.StrategyVersion.status == "approved").desc(), db.StrategyVersion.version.desc()
        )
    ).first()
    bt_oos = (bt_row.metrics or {}).get("out_of_sample", {}) if bt_row else {}
    oos_n = int(bt_oos.get("n") or 0)
    oos_exp = (
        Decimal(str(bt_oos["expectancy_r"])) if bt_oos.get("expectancy_r") is not None else None
    )
    if oos_n >= pf.MIN_SAMPLE and oos_exp is not None and oos_exp < 0:
        s.add(
            db.Veto(
                run_id=rec.run_id,
                symbol=c.instrument.symbol,
                strategy_id=c.strategy_id,
                reasons=["STRATEGY_NEGATIVE_BACKTEST"],
                candidate=c.model_dump(mode="json"),
            )
        )
        s.flush()
        _notify_veto(c.instrument.symbol, ["STRATEGY_NEGATIVE_BACKTEST"])
        return {"accepted": False, "verdict": "vetoed", "reasons": ["STRATEGY_NEGATIVE_BACKTEST"]}
    evidence_status = (
        "passed_backtest_gates"
        if bt_row and (bt_row.metrics or {}).get("passed_backtest_gates")
        else "unproven (backtest sample < 30 or gates not passed)"
    )
    if hist.n < pf.MIN_SAMPLE and bt_oos.get("expectancy_r") is not None:
        # framework #3: evidence = backtest stats from the results registry (out-of-sample part)
        ev_exp, ev_n, ev_src = (
            Decimal(str(bt_oos["expectancy_r"])),
            int(bt_oos["n"]),
            "backtest_oos",
        )
    cf = conf.score(
        expectancy_r=ev_exp,
        n_trades=ev_n,
        regime_fit=fit_value(fit),
        votes=rec.votes,
        side=c.side,
        weights=active_weights(s),
        impact_cost_pct=c.impact_cost_pct,
    )
    if cf.band == "low" and published:
        s.add(
            db.Veto(
                run_id=rec.run_id,
                symbol=c.instrument.symbol,
                strategy_id=c.strategy_id,
                reasons=["CONFIDENCE_LOW_NOT_PUBLISHED"],
                candidate=c.model_dump(mode="json"),
            )
        )
        s.flush()
        notify.publish(
            notify.AGENT,
            {
                "type": "veto",
                "kind": "veto",
                "symbol": c.instrument.symbol,
                "text": "Not published: confidence too low",
            },
        )
        return {
            "accepted": False,
            "verdict": "not_published",
            "reasons": ["CONFIDENCE_LOW_NOT_PUBLISHED"],
            "confidence": str(cf.score),
        }
    rid = str(uuid.uuid4())
    record = rec.model_dump(mode="json")
    record["schema_version"] = REC_SCHEMA_VERSION
    record["computed"] = {
        "quantity": decision.quantity,
        "lots": decision.lots,
        "risk_inr": str(decision.risk_inr.quantize(Decimal("0.01"))),
        "risk_pct": str(decision.risk_pct.quantize(Decimal("0.001"))),
        "reward_risk": str(decision.reward_risk.quantize(Decimal("0.01"))),
        "costs_est_inr": str(decision.costs_inr.quantize(Decimal("0.01"))),
        "risk_reasons": decision.reasons,
        "verdict": decision.verdict,
        "confidence": {
            "score": str(cf.score),
            "band": cf.band,
            "parts": cf.parts,
            "note": "Ranks ideas; NOT a probability of profit.",
        },
        "lifecycle": {
            "strategy_version": c.strategy_version,
            "status": elig.status,
            "validation": elig.validation,
            "note": "Only 'validated' results passed the promotion gates.",
        },
        "provenance": {
            "schema_version": REC_SCHEMA_VERSION,
            "pipeline": book,
            "source": source,
            "correlation_id": rec.run_id,
            "decision_id": owner.decision_id if owner else None,
            "idempotency_key": key,
            "instrument_id": instrument_id(c.instrument),
            "data_as_of": c.as_of.astimezone(UTC).isoformat(),
            "data_age_s": int((now - c.as_of).total_seconds()),
            "submitted_at": now.astimezone(UTC).isoformat(),
            "sim_version": SIM_VERSION,
            "rules_version": rules.sim.version,
            # lineage (Milestone C, docs/DATA_LINEAGE.md): ids and hashes, never copied payloads
            "config_hashes": {
                "risk_config": _hash(cfg.model_dump_json()),
                "fundamentals_profiles": {n: p.hash for n, p in fe.profiles().items()},
            },
            "snapshot_checksums": _checksums(s, [*c.snapshot_ids, reg.id, news.id]),
            # AI lineage (Milestone D): agent prompt files and declared model, hashes only;
            # None for code-only sources (strategy scans, CLI, direct) - no model involved
            "agent_lineage": agent_lineage([agent, LEADER if consensus else ""]) if agent else None,
        },
        "regime_snapshot": reg.id,
        "regime_provenance": regime.provenance(),
        "news_snapshot": news.id,
        "event_mode": mode,
        "evidence": {
            **hist.as_dict(),
            "used": ev_src,
            "status": evidence_status,
            "n_used": ev_n,
            "expectancy_r_used": str(ev_exp) if ev_exp is not None else None,
        },
    }
    s.add(
        db.Recommendation(
            id=rid,
            run_id=rec.run_id,
            created_at=now,
            strategy_id=c.strategy_id,
            strategy_version=c.strategy_version,
            timeframe=c.timeframe.value,
            exchange=c.instrument.exchange,
            symbol=c.instrument.symbol,
            segment=c.instrument.segment.value,
            side=c.side.value,
            entry_type=c.entry_type,
            entry=c.entry,
            stop_loss=c.stop_loss,
            targets=[t.model_dump(mode="json") for t in c.targets],
            valid_until=c.valid_until,
            quantity=decision.quantity,
            lots=decision.lots,
            lot_size=c.instrument.lot_size,
            risk_inr=decision.risk_inr,
            risk_pct=decision.risk_pct,
            reward_risk=decision.reward_risk,
            costs_est_inr=decision.costs_inr,
            confidence_score=cf.score,
            confidence_band=cf.band,
            status="proposed",
            phase=cfg.phase,
            record=record,
            agent=owner.agent if owner else "",
            horizon=owner.horizon if owner else "",
            instrument_kind=owner.instrument_kind if owner else "equity",
            decision_id=owner.decision_id if owner else None,
            published=published,
        )
    )
    s.flush()  # parent row first: paper_trades and rec_events reference it
    s.add(db.PaperTrade(rec_id=rid))
    s.add(
        db.RecEvent(rec_id=rid, at=now, event="proposed", price=c.entry, quantity=decision.quantity)
    )
    s.flush()
    if not published:
        return {
            "accepted": True,
            "id": rid,
            "verdict": decision.verdict,
            "book": "agent",
            **record["computed"],
        }
    notify.publish(
        notify.RECS,
        {
            "type": "rec",
            "kind": "rec_proposed",
            "rec_id": rid,
            "symbol": c.instrument.symbol,
            "side": c.side.value.upper(),
            "confidence": str(cf.score),
        },
    )
    return {
        "accepted": True,
        "id": rid,
        "verdict": decision.verdict,
        "book": "leader",
        **record["computed"],
    }


def open_recommendations(s: Session) -> list[db.Recommendation]:
    return list(s.scalars(select(db.Recommendation).where(db.Recommendation.status.in_(OPEN))))


def update_paper(s: Session, bars_for: Any, rules: Rules, now: datetime) -> list[dict[str, str]]:
    """Re-simulate every not-final recommendation from real bars. ``bars_for(rec) -> list[Bar]``."""
    from retcom_market.advisor.costs import Segment
    from retcom_market.advisor.paper import PaperInput, simulate

    changed: list[dict[str, str]] = []
    for r in open_recommendations(s):
        bars = bars_for(r)
        if bars is None:
            changed.append(
                {"id": r.id, "symbol": r.symbol, "status": r.status, "note": "no_price_data"}
            )
            continue
        cand = r.record["candidate"]
        inp = PaperInput(
            side=r.side,  # type: ignore[arg-type]
            entry_type=r.entry_type,  # type: ignore[arg-type]
            entry=r.entry,
            stop=r.stop_loss,
            targets=tuple((Decimal(t["price"]), int(t["pct_qty"])) for t in r.targets),
            quantity=r.quantity,
            created_at=r.created_at,
            valid_until=r.valid_until,
            timeframe=r.timeframe,
            segment=Segment(r.segment),
            holding_days_max=int(cand["holding_days_max"]),
            impact_cost_pct=Decimal(str(cand.get("impact_cost_pct", "0.05"))),
            invalidation_rule=str(r.record["invalidation"]["rule"]),
            last_day=date.fromisoformat(str(cand["instrument"]["expiry"]))
            if r.segment == "options" and cand["instrument"].get("expiry")
            else None,
        )
        res = simulate(inp, bars, rules)
        pt = s.get(db.PaperTrade, r.id) or db.PaperTrade(rec_id=r.id)
        pt.entry_at, pt.entry_price, pt.qty_open, pt.qty_closed = (
            res.entry_at,
            res.entry_price,
            res.qty_open,
            res.qty_closed,
        )
        pt.exit_value, pt.exit_at, pt.exit_reason = res.exit_value, res.exit_at, res.exit_reason
        pt.gross_pnl, pt.charges, pt.net_pnl, pt.r_multiple = (
            res.gross_pnl,
            res.charges,
            res.net_pnl,
            res.r_multiple,
        )
        pt.mae, pt.mfe, pt.last_checked_at = res.mae, res.mfe, now
        pt.mark_price, pt.mark_at, pt.mark_pnl = res.mark_price, res.mark_at, res.mark_pnl
        s.merge(pt)
        known = {
            (e.event, e.at)
            for e in s.scalars(select(db.RecEvent).where(db.RecEvent.rec_id == r.id))
        }
        for at, ev, px, qty in res.events:
            if (ev, at) not in known:
                s.add(db.RecEvent(rec_id=r.id, at=at, event=ev, price=px, quantity=qty))
        if res.status != r.status:
            changed.append({"id": r.id, "symbol": r.symbol, "from": r.status, "to": res.status})
            r.status = res.status
    s.flush()
    return changed

"""The session controller: create, advance, cancel, retry.

``advance`` is the only place that moves a session forward. The worker calls it every loop and
the API after each command. It copies job states onto the stages, queues every stage whose
inputs are ready, and closes the session. It is safe to repeat and to run from two processes
(row locks), and it holds no state in memory, so a restart loses nothing."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from retcom_market.advisor import db, notify
from retcom_market.agents.registry import AGENTS
from retcom_market.jobs import queue
from retcom_market.jobs.config import JobsCfg
from retcom_market.llm.errors import TEXT as LLM_TEXT
from retcom_market.research import phase as ph
from retcom_market.research.config import ResearchCfg, default_cfg

RS, ST, EV = db.ResearchSession, db.ResearchStage, db.ResearchEvent
TERMINAL = frozenset({"completed", "failed", "skipped", "cancelled"})
LIVE = ("queued", "running", "cancelling")
NEEDS = "needs '"  # note of a step skipped only because an earlier one did not finish
RETRYABLE = ("partial", "failed", "cancelled")
AGENT_ORDER = (
    "news-trader",
    "fundamental-trader",
    "technical-trader",
    "option-trader",
    "fundtech-trader",
)
CLOSING = ("review", "advisor")  # written summaries: always redone on a retry


class ResearchError(ValueError):
    """A request that cannot be honoured; the message is safe to show."""


@dataclass(frozen=True)
class Spec:
    key: str
    title: str
    kind: str  # job kind
    needs: tuple[str, ...] = ()  # must have completed
    after: tuple[str, ...] = ()  # must have ended, in any way
    agent: str = ""


def agent_key(agent: str) -> str:
    return f"agent:{agent}"


_AGENTS = tuple(agent_key(a) for a in AGENT_ORDER)
SPECS: tuple[Spec, ...] = (
    Spec("readiness", "Check system and data", "research_stage"),
    Spec("refresh", "Update market data", "research_stage", needs=("readiness",)),
    Spec("scan", "Scan strategies and collect evidence", "research_stage",
         needs=("readiness",), after=("refresh",)),
    *(
        Spec(agent_key(a), AGENTS[a].name, "research_agent", needs=("scan",), agent=a,
             after=(agent_key("fundamental-trader"), agent_key("technical-trader"))
             if a == "fundtech-trader" else ())
        for a in AGENT_ORDER
    ),
    Spec("consensus", "Combine votes and check risk", "research_stage", needs=("scan",),
         after=_AGENTS),
    Spec("hypotheses", "Turn ideas into testable strategies", "research_stage", needs=("scan",),
         after=_AGENTS),
    Spec("evaluation", "Judge the backtests", "research_stage", needs=("hypotheses",)),
    Spec("review", "Explain the results", "research_agent", needs=("evaluation",),
         agent="performance-reviewer"),
    Spec("advisor", "Financial Advisor summary", "research_agent", needs=("consensus",),
         after=("review",), agent="financial-advisor"),
)  # fmt: skip
BY_KEY = {x.key: x for x in SPECS}
BACKTEST_POS = 100  # backtest stages sort between "hypotheses" and "evaluation"


def _position(i: int, key: str) -> int:
    return (i + 1) * 10 + (BACKTEST_POS if key in ("evaluation", "review", "advisor") else 0)


def spec_of(key: str) -> Spec:
    if key.startswith("backtest:"):
        return Spec(key, "Backtest", "research_backtest", needs=("hypotheses",))
    return BY_KEY[key]


def add_event(s: Session, sid: str, stage: str, message: str, now: datetime,
              level: str = "info") -> None:  # fmt: skip
    s.add(EV(session_id=sid, at=now, stage=stage, level=level, message=message[:300]))


def _announce(messages: list[str]) -> None:
    for m in messages:
        notify.publish(notify.AGENT, {"type": "run", "kind": "research_update", "text": m})


# -- create ------------------------------------------------------------------------------------
def active_id(s: Session) -> str | None:
    return s.scalar(select(RS.id).where(RS.active.is_(True)))


def create(
    engine: Engine,
    jobs: JobsCfg,
    *,
    user_id: int,
    key: str,
    now: datetime,
    market: ph.Market | None = None,
    cfg: ResearchCfg | None = None,
) -> tuple[str, bool]:
    """Start a session. Returns (id, created). The same key, or a session already in progress,
    returns the existing one: a double click never starts two."""
    cfg, market = cfg or default_cfg(), market or ph.current(now)
    if not 8 <= len(key) <= 64:
        raise ResearchError("idempotency key must be 8 to 64 characters")

    def existing(s: Session) -> str | None:
        mine = s.scalar(select(RS.id).where(RS.user_id == user_id, RS.idempotency_key == key))
        return mine or active_id(s)

    try:
        with Session(engine) as s, s.begin():
            if (old := existing(s)) is not None:
                return old, False
            midnight = now.astimezone(ph.IST).replace(hour=0, minute=0, second=0, microsecond=0)
            n = s.scalar(select(func.count()).select_from(RS).where(RS.created_at >= midnight)) or 0
            if n >= cfg.max_sessions_per_day:
                raise ResearchError(f"daily limit reached: {cfg.max_sessions_per_day} sessions")
            sid = str(uuid.uuid4())
            s.add(RS(id=sid, user_id=user_id, idempotency_key=key, trigger="manual",
                     status="queued", active=True, phase=market.phase,
                     session_day=market.session_day, calendar_note=market.calendar_note,
                     created_at=now))  # fmt: skip
            s.flush()
            for i, sp in enumerate(SPECS):
                s.add(ST(session_id=sid, key=sp.key, position=_position(i, sp.key),
                         title=sp.title, agent=sp.agent))  # fmt: skip
            add_event(s, sid, "", f"research started ({ph.LABEL[market.phase]})", now)
    except IntegrityError:  # another click won the race
        with Session(engine) as s:
            if (old := existing(s)) is None:
                raise
            return old, False
    advance(engine, jobs, now, cfg)
    return sid, True


# -- advance -----------------------------------------------------------------------------------
def _stages(s: Session, sid: str) -> list[db.ResearchStage]:
    return list(
        s.scalars(
            select(ST)
            .where(ST.session_id == sid)
            .order_by(ST.position, ST.key)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    )


def _end(st: db.ResearchStage, status: str, now: datetime, error: str = "", note: str = "") -> None:
    st.status, st.finished_at = status, now
    st.error, st.note = error[:300], note[:200]


def safe_error(raw: str) -> str:
    """A job's stored error as text for the page: known messages only, never internals."""
    name, _, rest = raw.partition(": ")
    if name in ("LlmError", "RateLimited") and rest in LLM_TEXT.values():
        return rest
    if name == "StageError":
        return rest
    if raw.startswith("lease expired"):
        return "the worker stopped while this step was running"
    return f"internal error ({name or 'unknown'}); see the worker log"


class _Pass:
    """One ``advance`` over one locked session."""

    def __init__(self, s: Session, engine: Engine, jobs: JobsCfg, cfg: ResearchCfg,
                 sess: db.ResearchSession, now: datetime) -> None:  # fmt: skip
        self.s, self.engine, self.jobs, self.cfg = s, engine, jobs, cfg
        self.sess, self.now = sess, now
        self.stages = _stages(s, sess.id)
        self.said: list[str] = []

    def log(self, st: db.ResearchStage, message: str, level: str = "info") -> None:
        text = f"{st.title}: {message}"
        add_event(self.s, self.sess.id, st.key, text, self.now, level)
        self.said.append(f"Research: {text}")

    def sync(self) -> None:
        """Copy job states onto stages that are still open."""
        waiting = ""
        for st in self.stages:
            if st.status not in ("queued", "running") or st.job_id is None:
                continue
            job = self.s.get(db.Job, st.job_id, populate_existing=True)
            if job is None:
                _end(st, "failed", self.now, "the job disappeared from the queue")
            elif job.status == "running":
                if st.status != "running":
                    st.status, st.started_at = "running", job.started_at or self.now
                    self.log(st, "started")
                st.note = job.progress_note[:200]
                continue
            elif job.status in ("queued", "paused"):
                st.status = "queued"
                waiting = waiting or self._waiting()
                st.note = self._queue_note(job, waiting)
                self._overdue(st, job)
                continue
            elif job.status == "cancelled":
                _end(st, "cancelled", self.now)
            elif job.status == "failed":
                _end(st, "failed", self.now, safe_error(job.error))
            else:  # done, but the handler left no result: treat as a failure, never as success
                _end(st, "failed", self.now, "the job ended without a result")
            self.log(st, st.error or st.status, "error" if st.status == "failed" else "info")

    def _waiting(self) -> str:
        w = self.s.scalars(
            select(db.JobWorker).order_by(db.JobWorker.heartbeat_at.desc()).limit(1)
        ).first()
        return w.note if w is not None else ""

    @staticmethod
    def _queue_note(job: db.Job, waiting: str) -> str:
        if job.status == "paused":
            return "paused in the job queue"
        for part in waiting.split("; "):
            klass, _, why = part.partition(": ")
            if klass == job.klass and why:
                return f"waiting for free resources ({why})"[:200]
        return "trying again after an error" if job.attempts else "waiting for a free slot"

    def _overdue(self, st: db.ResearchStage, job: db.Job) -> None:
        limit = timedelta(hours=self.cfg.backtest_wait_h)
        if st.key.startswith("backtest:") and self.now - job.created_at > limit:
            queue.cancel(self.engine, job.id, self.now)
            _end(st, "skipped", self.now, note="not enough free memory to run it in time")
            self.log(st, st.note, "warn")

    def launch(self) -> None:
        """Queue every stage whose inputs are ready; skip those that can never run."""
        changed = True
        while changed:
            changed = False
            state = {x.key: x.status for x in self.stages}
            for st in self.stages:
                if st.status != "pending":
                    continue
                sp = spec_of(st.key)
                after = sp.after
                if st.key == "evaluation":
                    after = tuple(k for k in state if k.startswith("backtest:"))
                if any(state[k] not in TERMINAL for k in (*sp.needs, *after)):
                    continue
                missing = [k for k in sp.needs if state[k] != "completed"]
                if missing:
                    first = spec_of(missing[0]).title
                    _end(st, "skipped", self.now, note=f"{NEEDS}{first}', which did not finish")
                    self.log(st, "skipped", "warn")
                    changed = True
                    continue
                self._enqueue(st, sp)

    def _enqueue(self, st: db.ResearchStage, sp: Spec) -> None:
        key = f"research:{self.sess.id}:{st.key}:{st.attempt}"
        payload = {"session_id": self.sess.id, "stage": st.key, "attempt": st.attempt}
        jid = queue.enqueue(self.engine, self.jobs, sp.kind, payload, now=self.now,
                            requested_by="research", dedupe_key=key, max_attempts=2,
                            once=True)  # fmt: skip
        if jid is None:  # queued by an earlier pass that stopped before saving the stage
            jid = self.s.scalar(select(db.Job.id).where(db.Job.dedupe_key == key))
        st.job_id, st.status, st.note = jid, "queued", "waiting for a free slot"
        if self.sess.status == "queued":
            self.sess.status, self.sess.started_at = "running", self.now

    def cancel(self) -> None:
        self.sess.status = "cancelling"
        for st in self.stages:
            if st.status == "pending":
                _end(st, "cancelled", self.now)
            elif st.status in ("queued", "running") and st.job_id is not None:
                job = self.s.get(db.Job, st.job_id)
                if job is None or job.status in queue.DONE:
                    continue
                if queue.cancel(self.engine, job.id, self.now) == "cancelled" or self._dead(job):
                    _end(st, "cancelled", self.now)

    def _dead(self, job: db.Job) -> bool:
        return job.lease_until is not None and job.lease_until < self.now

    def close(self) -> None:
        from retcom_market.research import view

        states = [x.status for x in self.stages]
        finished = sum(x == "completed" for x in states)
        ended = 100 * sum(x in TERMINAL for x in states) // max(1, len(states))
        self.sess.progress = max(self.sess.progress, min(ended, 99))
        if any(x not in TERMINAL for x in states):
            return
        by = {x.key: x.status for x in self.stages}
        if self.sess.cancel_requested:
            status = "cancelled"
        elif by["scan"] != "completed":
            status = "failed"
        else:
            status = "partial" if {"failed", "skipped"} & set(states) else "completed"
        self.sess.status, self.sess.active, self.sess.finished_at = status, None, self.now
        # a session that failed or was stopped shows what it really finished
        done = status in ("completed", "partial")
        self.sess.progress = 100 if done else 100 * finished // len(states)
        failed = [x for x in self.stages if x.status == "failed"]
        self.sess.error = "; ".join(f"{x.title}: {x.error}" for x in failed)[:300]
        self.sess.summary = view.summary(self.s, self.sess, self.stages)
        add_event(self.s, self.sess.id, "", f"research {status}", self.now,
                  "info" if status == "completed" else "warn")  # fmt: skip
        self.said.append(f"Research {status}")


def advance(engine: Engine, jobs: JobsCfg, now: datetime, cfg: ResearchCfg | None = None) -> bool:
    """Move the live session forward one pass. False when there is none (or another process is
    already doing it)."""
    with Session(engine) as s, s.begin():
        sess = s.scalars(
            select(RS).where(RS.active.is_(True)).with_for_update(skip_locked=True)
        ).first()
        if sess is None:
            return False
        p = _Pass(s, engine, jobs, cfg or default_cfg(), sess, now)
        p.sync()
        if sess.cancel_requested:
            p.cancel()
        else:
            p.launch()
        p.close()
    _announce(p.said)
    return True


# -- cancel and retry --------------------------------------------------------------------------
def _locked(s: Session, sid: str) -> db.ResearchSession:
    row = s.get(RS, sid, with_for_update=True)
    if row is None:
        raise LookupError("no such session")
    return row


def cancel(engine: Engine, jobs: JobsCfg, sid: str, now: datetime) -> str:
    """Stop this session's own jobs. Open paper positions and their monitoring are not touched."""
    with Session(engine) as s, s.begin():
        sess = _locked(s, sid)
        if sess.status not in LIVE:
            raise ResearchError(f"the session is already {sess.status}")
        if not sess.cancel_requested:
            sess.cancel_requested, sess.status = True, "cancelling"
            add_event(s, sid, "", "cancel requested", now, "warn")
    advance(engine, jobs, now)
    with Session(engine) as s:
        return s.scalar(select(RS.status).where(RS.id == sid)) or ""


def retry(
    engine: Engine,
    jobs: JobsCfg,
    sid: str,
    now: datetime,
    market: ph.Market | None = None,
    cfg: ResearchCfg | None = None,
) -> None:
    """Run the unfinished steps again. Completed steps keep their results, except the written
    summaries, and idea filing when an agent runs again (it skips ideas already filed)."""
    cfg, market = cfg or default_cfg(), market or ph.current(now)
    try:
        with Session(engine) as s, s.begin():
            sess = _locked(s, sid)
            if sess.status not in RETRYABLE:
                raise ResearchError(f"a {sess.status} session cannot be retried")
            if sess.finished_at is None or now - sess.finished_at > timedelta(
                hours=cfg.retry_hours
            ):
                raise ResearchError("too old to retry: start a new session")
            if active_id(s) is not None:
                raise ResearchError("another research session is running")
            stages = _stages(s, sid)
            again = {x.key for x in stages if x.status != "completed"}
            if any(k.startswith("agent:") for k in again):
                again |= {"hypotheses", "evaluation"}
            if any(k.startswith("backtest:") for k in again):
                again.add("evaluation")
            again |= set(CLOSING)
            for st in stages:
                if st.key in again:
                    st.status, st.attempt, st.job_id = "pending", st.attempt + 1, None
                    st.error, st.note, st.result = "", "", {}
                    st.started_at = st.finished_at = None
            if "scan" in again:  # nothing was scanned yet: use today's data
                sess.phase, sess.session_day = market.phase, market.session_day
                sess.calendar_note = market.calendar_note
            sess.status, sess.active, sess.cancel_requested = "running", True, False
            sess.finished_at, sess.error, sess.progress, sess.summary = None, "", 0, {}
            add_event(s, sid, "", "retry started", now)
    except IntegrityError:
        raise ResearchError("another research session is running") from None
    advance(engine, jobs, now, cfg)

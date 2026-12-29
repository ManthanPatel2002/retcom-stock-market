"""The job queue on ``advisor.jobs``: enqueue (deduped), claim with ``FOR UPDATE SKIP LOCKED``,
heartbeat/lease, finish, fail with backoff, cancel/pause/resume/retry, recover expired leases,
prune. Every function takes the time explicitly (tests drive the clock)."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import delete, func, select, text, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from retcom_market.advisor import db as adb
from retcom_market.jobs.config import JobsCfg

J = adb.Job
ACTIVE = ("queued", "running", "paused")
DONE = ("done", "failed", "cancelled")
# Same condition as the partial unique index ``uq_advisor_jobs_dedupe_active``. Literal on purpose:
# with bound values PostgreSQL cannot match the index once the statement is prepared with a generic
# plan (after about 10 inserts on one connection).
ACTIVE_SQL = text("status IN ('queued', 'running', 'paused')")
MAX_PAYLOAD_KEYS = 32
CLAIM_LOCK = 0x52_4A_4F_42  # advisory lock key ("RJOB")


class JobError(ValueError):
    """A queue request that cannot be honoured (unknown kind, wrong state, ...)."""


@dataclass(frozen=True)
class Claimed:
    id: int
    kind: str
    klass: str
    payload: dict[str, Any]
    attempts: int


def enqueue(
    engine: Engine,
    cfg: JobsCfg,
    kind: str,
    payload: dict[str, Any] | None = None,
    *,
    now: datetime,
    requested_by: str,
    dedupe_key: str | None = None,
    run_after: datetime | None = None,
    max_attempts: int = 3,
    once: bool = False,
) -> int | None:
    """Queue one job. Returns its id, or None when an active job has the same ``dedupe_key``
    (or, with ``once``, any job ever had it: the scheduler's slots)."""
    klass = cfg.kinds.get(kind)
    if klass is None:
        raise JobError(f"unknown job kind {kind!r}")
    body = dict(payload or {})
    if len(body) > MAX_PAYLOAD_KEYS:
        raise JobError("payload too large")
    if not 1 <= max_attempts <= 10:
        raise JobError("max_attempts must be 1..10")
    with Session(engine) as s, s.begin():
        if (
            once
            and dedupe_key is not None
            and s.scalar(select(J.id).where(J.dedupe_key == dedupe_key).limit(1)) is not None
        ):
            return None
        stmt = (
            pg_insert(J)
            .values(
                kind=kind,
                klass=klass,
                priority=cfg.classes[klass].priority,
                status="queued",
                dedupe_key=dedupe_key,
                payload=body,
                result={},
                progress=0,
                progress_note="",
                attempts=0,
                max_attempts=max_attempts,
                run_after=run_after or now,
                lease_until=None,
                worker="",
                cancel_requested=False,
                error="",
                requested_by=requested_by[:40],
                created_at=now,
            )
            .on_conflict_do_nothing(index_elements=["dedupe_key"], index_where=ACTIVE_SQL)
            .returning(J.id)
        )
        return s.scalar(stmt)


def running_by_class(s: Session) -> dict[str, int]:
    rows = s.execute(select(J.klass, func.count()).where(J.status == "running").group_by(J.klass))
    return {k: int(n) for k, n in rows.all()}


def claim(
    engine: Engine, cfg: JobsCfg, worker: str, now: datetime, classes: Iterable[str]
) -> Claimed | None:
    """Take the most urgent due job of an allowed class that is under its concurrency cap."""
    allowed = set(classes)
    if not allowed:
        return None
    with Session(engine) as s, s.begin():
        # claims are serialised (cheap: one short transaction each) so the class caps hold
        # across workers; SKIP LOCKED still keeps a claim from waiting on rows being finished
        if s.get_bind().dialect.name == "postgresql":
            s.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": CLAIM_LOCK})
        busy = running_by_class(s)
        allowed = {c for c in allowed if busy.get(c, 0) < cfg.classes[c].concurrency}
        if not allowed:
            return None
        job = s.scalars(
            select(J)
            .where(J.status == "queued", J.run_after <= now, J.klass.in_(sorted(allowed)))
            .order_by(J.priority, J.run_after, J.id)
            .limit(1)
            .with_for_update(skip_locked=True)
        ).first()
        if job is None:
            return None
        job.status, job.worker, job.attempts = "running", worker[:64], job.attempts + 1
        job.started_at, job.lease_until = now, now + timedelta(seconds=cfg.worker.lease_s)
        job.cancel_requested, job.error = False, ""
        return Claimed(job.id, job.kind, job.klass, dict(job.payload or {}), job.attempts)


def heartbeat(
    engine: Engine,
    cfg: JobsCfg,
    job_id: int,
    worker: str,
    now: datetime,
    progress: int | None = None,
    note: str | None = None,
) -> bool:
    """Extend the lease. Returns True when the job should stop (cancel requested or the lease
    was lost to another worker)."""
    with Session(engine) as s, s.begin():
        job = s.get(J, job_id, with_for_update=True)
        if job is None or job.status != "running" or job.worker != worker:
            return True
        job.lease_until = now + timedelta(seconds=cfg.worker.lease_s)
        if progress is not None:
            job.progress = max(0, min(100, int(progress)))
        if note is not None:
            job.progress_note = note[:120]
        return bool(job.cancel_requested)


def finish(engine: Engine, job_id: int, worker: str, now: datetime, result: dict[str, Any]) -> None:
    with Session(engine) as s, s.begin():
        job = s.get(J, job_id, with_for_update=True)
        if job is None or job.status != "running" or job.worker != worker:
            return
        job.status = "cancelled" if job.cancel_requested else "done"
        job.result, job.progress, job.finished_at, job.lease_until = result, 100, now, None


def backoff(cfg: JobsCfg, attempts: int) -> timedelta:
    w = cfg.worker
    return timedelta(seconds=min(w.backoff_base_s * 2 ** max(attempts - 1, 0), w.backoff_max_s))


def fail(
    engine: Engine, cfg: JobsCfg, job_id: int, worker: str, now: datetime, error: str
) -> str | None:
    """Record a failure: back to the queue with backoff while attempts remain, else ``failed``.
    Returns the new status (None if the job was no longer ours)."""
    with Session(engine) as s, s.begin():
        job = s.get(J, job_id, with_for_update=True)
        if job is None or job.status != "running" or job.worker != worker:
            return None
        job.error, job.lease_until = error[:200], None
        if job.cancel_requested:
            job.status, job.finished_at = "cancelled", now
        elif job.attempts < job.max_attempts:
            job.status, job.run_after = "queued", now + backoff(cfg, job.attempts)
        else:
            job.status, job.finished_at = "failed", now
        return job.status


def release(engine: Engine, job_id: int, worker: str) -> None:
    """Hand a running job back without counting the attempt (graceful shutdown)."""
    with Session(engine) as s, s.begin():
        s.execute(
            update(J)
            .where(J.id == job_id, J.status == "running", J.worker == worker)
            .values(status="queued", lease_until=None, worker="", attempts=J.attempts - 1)
        )


def recover(engine: Engine, cfg: JobsCfg, now: datetime) -> int:
    """Running jobs whose lease ran out (their worker died): retry or fail them."""
    n = 0
    with Session(engine) as s, s.begin():
        for job in s.scalars(
            select(J)
            .where(J.status == "running", J.lease_until < now)
            .with_for_update(skip_locked=True)
        ):
            n += 1
            job.error, job.lease_until = "lease expired (worker stopped)", None
            if job.attempts < job.max_attempts and not job.cancel_requested:
                job.status, job.run_after = "queued", now + backoff(cfg, job.attempts)
            else:
                job.status, job.finished_at = (
                    ("cancelled" if job.cancel_requested else "failed"),
                    now,
                )
    return n


def _move(engine: Engine, job_id: int, allowed: tuple[str, ...], **values: Any) -> str:
    with Session(engine) as s, s.begin():
        job = s.get(J, job_id, with_for_update=True)
        if job is None:
            raise JobError("no such job")
        if job.status not in allowed:
            raise JobError(f"job is {job.status}")
        for k, v in values.items():
            setattr(job, k, v)
        return job.status


def cancel(engine: Engine, job_id: int, now: datetime) -> str:
    """Queued/paused: cancelled at once. Running: the worker stops it at the next heartbeat."""
    with Session(engine) as s, s.begin():
        job = s.get(J, job_id, with_for_update=True)
        if job is None:
            raise JobError("no such job")
        if job.status in ("queued", "paused"):
            job.status, job.finished_at = "cancelled", now
        elif job.status == "running":
            job.cancel_requested = True
        else:
            raise JobError(f"job is {job.status}")
        return job.status


def pause(engine: Engine, job_id: int) -> str:
    return _move(engine, job_id, ("queued",), status="paused")


def resume(engine: Engine, job_id: int, now: datetime) -> str:
    return _move(engine, job_id, ("paused",), status="queued", run_after=now)


def retry(engine: Engine, job_id: int, now: datetime) -> str:
    """A failed or cancelled job runs again with fresh attempts (same row keeps the history)."""
    return _move(
        engine, job_id, ("failed", "cancelled"), status="queued", run_after=now, attempts=0,
        error="", cancel_requested=False, finished_at=None, progress=0, progress_note="",
    )  # fmt: skip


def prune(engine: Engine, cfg: JobsCfg, now: datetime) -> dict[str, int]:
    """Delete finished jobs, and the event trail of closed opportunities that never became a
    recommendation, older than the retention. Trails behind a rec (the rec → paper audit) stay."""
    cut = now - timedelta(days=cfg.worker.retention_days)
    o, e = adb.Opportunity, adb.OpportunityEvent
    with Session(engine) as s, s.begin():
        jobs = s.execute(delete(J).where(J.status.in_(DONE), J.finished_at < cut))
        closed = select(o.id).where(o.closed_at.is_not(None), o.closed_at < cut, o.rec_id.is_(None))
        evs = s.execute(delete(e).where(e.opportunity_id.in_(closed), e.at < cut))
        return {
            "jobs": int(getattr(jobs, "rowcount", 0) or 0),
            "opportunity_events": int(getattr(evs, "rowcount", 0) or 0),
        }


def depth(engine: Engine) -> dict[str, dict[str, int]]:
    """Counts by status and class, for the System page."""
    with Session(engine) as s:
        rows = s.execute(
            select(J.status, J.klass, func.count())
            .where(J.status.in_(ACTIVE))
            .group_by(J.status, J.klass)
        ).all()
    out: dict[str, dict[str, int]] = {}
    for st, kl, n in rows:
        out.setdefault(st, {})[kl] = int(n)
    return out

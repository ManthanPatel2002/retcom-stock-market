"""advisor.jobs queue: dedupe, priority, class caps, SKIP LOCKED, leases, backoff, controls,
recovery and pruning (real PostgreSQL)."""

from __future__ import annotations

import threading
import uuid
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from retcom_market.advisor import db as adb
from retcom_market.jobs import queue
from retcom_market.jobs.config import load_jobs

CFG = load_jobs()
T0 = datetime(2026, 12, 18, 10, 0, tzinfo=UTC)
ALL = list(CFG.classes)


def q(engine: Engine, kind: str, **kw: object) -> int | None:
    return queue.enqueue(engine, CFG, kind, now=kw.pop("now", T0), requested_by="test", **kw)  # type: ignore[arg-type]


def status(engine: Engine, jid: int) -> adb.Job:
    with Session(engine) as s:
        j = s.get(adb.Job, jid)
        assert j is not None
        return j


def test_enqueue_dedupes_active_and_once(clean: Engine) -> None:
    a = q(clean, "prune", dedupe_key="k")
    assert a is not None and q(clean, "prune", dedupe_key="k") is None
    with pytest.raises(queue.JobError):
        q(clean, "launch_rockets")
    j = queue.claim(clean, CFG, "w1", T0, ALL)
    assert j is not None
    queue.finish(clean, j.id, "w1", T0, {"ok": 1})
    assert q(clean, "prune", dedupe_key="k", once=True) is None  # slot already used
    assert q(clean, "prune", dedupe_key="k") is not None  # finished: free again


def test_enqueue_many_times_on_one_connection(clean: Engine) -> None:
    """The statement gets prepared after a few runs; the partial index must still match."""
    ids = [q(clean, "prune", dedupe_key=f"slot-{i}") for i in range(30)]
    assert None not in ids and len(set(ids)) == 30
    assert q(clean, "prune", dedupe_key="slot-3") is None


def test_claim_order_due_time_and_class_cap(clean: Engine) -> None:
    bt = q(clean, "backtest", payload={"strategy_id": "tech_pullback"})
    later = q(clean, "provider_health", run_after=T0 + timedelta(minutes=5))
    scan = q(clean, "scan_eod")
    mon = q(clean, "opp_monitor")
    got = [queue.claim(clean, CFG, "w1", T0, ALL) for _ in range(4)]
    # monitor first (priority), then scan, then backtest; the not-yet-due one waits
    assert [g.id if g else None for g in got] == [mon, scan, bt, None]
    assert queue.claim(clean, CFG, "w1", T0 + timedelta(minutes=6), ALL) is None  # monitor cap 1
    with Session(clean) as s:
        assert queue.running_by_class(s) == {"monitor": 1, "scan": 1, "backtest": 1}
    assert later is not None and status(clean, later).status == "queued"
    assert queue.claim(clean, CFG, "w1", T0, ["ingest"]) is None  # class not allowed


def test_concurrent_claims_never_share_a_job(clean: Engine) -> None:
    ids = [q(clean, "prune", dedupe_key=f"p{i}") for i in range(3)]
    ids += [q(clean, "coverage_refresh", dedupe_key=f"c{i}") for i in range(3)]
    got: list[int] = []
    lock = threading.Lock()

    def grab(name: str) -> None:
        j = queue.claim(clean, CFG, name, T0, ["maintenance", "ingest"])
        if j:
            with lock:
                got.append(j.id)

    ts = [threading.Thread(target=grab, args=(f"w{i}",)) for i in range(8)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert len(got) == len(set(got)) == 2  # one per class (caps), never the same row twice


def test_heartbeat_fail_backoff_then_failed(clean: Engine) -> None:
    jid = q(clean, "prune", max_attempts=2)
    assert jid is not None
    j = queue.claim(clean, CFG, "w1", T0, ALL)
    assert j is not None and j.attempts == 1
    assert queue.heartbeat(clean, CFG, jid, "w1", T0, 40, "half") is False
    assert queue.heartbeat(clean, CFG, jid, "intruder", T0) is True  # not its job
    assert queue.fail(clean, CFG, jid, "w1", T0, "boom") == "queued"
    row = status(clean, jid)
    assert row.run_after == T0 + timedelta(seconds=CFG.worker.backoff_base_s)
    assert row.progress == 40 and row.error == "boom"
    assert queue.claim(clean, CFG, "w1", T0, ALL) is None  # waiting for the backoff
    t1 = row.run_after
    assert queue.claim(clean, CFG, "w1", t1, ALL) is not None
    assert queue.fail(clean, CFG, jid, "w1", t1, "boom again") == "failed"
    assert queue.backoff(CFG, 30).total_seconds() == CFG.worker.backoff_max_s


def test_cancel_pause_resume_retry(clean: Engine) -> None:
    a, b = q(clean, "prune", dedupe_key="a"), q(clean, "coverage_refresh", dedupe_key="b")
    assert a is not None and b is not None
    assert queue.pause(clean, a) == "paused"
    assert queue.claim(clean, CFG, "w1", T0, ["maintenance"]) is None
    assert queue.resume(clean, a, T0) == "queued"
    with pytest.raises(queue.JobError):
        queue.resume(clean, a, T0)
    j = queue.claim(clean, CFG, "w1", T0, ["maintenance"])
    assert j is not None and j.id == a
    assert queue.cancel(clean, a, T0) == "running"  # asks the worker
    assert queue.heartbeat(clean, CFG, a, "w1", T0) is True
    assert queue.fail(clean, CFG, a, "w1", T0, "stopped on request") == "cancelled"
    assert queue.cancel(clean, b, T0) == "cancelled"
    with pytest.raises(queue.JobError):
        queue.pause(clean, b)
    assert queue.retry(clean, b, T0) == "queued" and status(clean, b).attempts == 0
    with pytest.raises(queue.JobError):
        queue.cancel(clean, 99999, T0)


def test_expired_lease_is_recovered_and_release_keeps_attempts(clean: Engine) -> None:
    a, b = q(clean, "prune", dedupe_key="a"), q(clean, "scan_eod", dedupe_key="b")
    assert a is not None and b is not None
    assert queue.claim(clean, CFG, "dead", T0, ALL).id == b  # type: ignore[union-attr]
    assert queue.claim(clean, CFG, "alive", T0, ALL).id == a  # type: ignore[union-attr]
    queue.release(clean, a, "alive")
    assert status(clean, a).status == "queued" and status(clean, a).attempts == 0
    assert queue.recover(clean, CFG, T0 + timedelta(seconds=CFG.worker.lease_s - 1)) == 0
    assert queue.recover(clean, CFG, T0 + timedelta(seconds=CFG.worker.lease_s + 1)) == 1
    row = status(clean, b)
    assert row.status == "queued" and "lease expired" in row.error


def test_prune_keeps_recent_jobs_and_rec_linked_trails(clean: Engine) -> None:
    old = T0 - timedelta(days=CFG.worker.retention_days + 1)
    jid = q(clean, "prune", now=old)
    assert jid is not None
    queue.claim(clean, CFG, "w1", old, ALL)
    queue.finish(clean, jid, "w1", old, {})
    keep = q(clean, "prune", dedupe_key="new")
    ids = {}
    with Session(clean) as s, s.begin():
        for tag, rec in (("noise", None), ("traded", "rec-1")):
            o = adb.Opportunity(
                id=str(uuid.uuid4()), strategy_id="tech_pullback", strategy_version=1,
                agent="technical-trader", style="swing", symbol=tag.upper(), side="buy",
                state="expired", setup_day=date(2026, 10, 1), last_seen_day=date(2026, 10, 1),
                trigger="", reasons=[], rec_id=rec, data_quality={}, created_at=old,
                updated_at=old, closed_at=old,
            )  # fmt: skip
            s.add(o)
            s.flush()
            s.add(adb.OpportunityEvent(opportunity_id=o.id, at=old, from_state="",
                                       to_state="forming", reason="x"))  # fmt: skip
            ids[tag] = o.id
    assert queue.prune(clean, CFG, T0) == {"jobs": 1, "opportunity_events": 1}
    with Session(clean) as s:
        left = s.scalars(select(adb.OpportunityEvent.opportunity_id)).all()
        assert left == [ids["traded"]]
        assert s.get(adb.Job, keep) is not None
    with clean.begin() as c:
        c.execute(adb.OpportunityEvent.__table__.delete())  # type: ignore[attr-defined]
        c.execute(adb.Opportunity.__table__.delete())  # type: ignore[attr-defined]

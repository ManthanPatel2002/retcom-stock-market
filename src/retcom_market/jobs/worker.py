"""The job worker: heartbeats, schedule ticks, lease recovery, the live research session,
resource-gated claims, one thread per running job (a backtest's thread only supervises its
subprocess). ``step()`` is one loop iteration so tests can drive it; ``run()`` loops until asked to
stop, then drains."""

from __future__ import annotations

import logging
import os
import socket
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import inspect
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from retcom_market.advisor import db as adb
from retcom_market.jobs import queue, resources, scheduler
from retcom_market.jobs.config import JobsCfg, ScheduleCfg
from retcom_market.jobs.handlers import HANDLERS, SECRETISH, Ctx, JobStopped
from retcom_market.md.settings import MdSettings
from retcom_market.research import session as research

log = logging.getLogger("retcom.jobs.worker")
SCHEDULE_GRACE = timedelta(minutes=10)  # on start, slots this recent still run


def default_name() -> str:
    return f"{socket.gethostname()[:40]}:{os.getpid()}"


@dataclass
class Running:
    job: queue.Claimed
    stop: threading.Event = field(default_factory=threading.Event)
    progress: int = 0
    note: str = ""
    thread: threading.Thread | None = None
    outcome: str = ""


class Worker:
    def __init__(
        self,
        engine: Engine,
        settings: MdSettings,
        cfg: JobsCfg,
        schedule: ScheduleCfg | None,
        *,
        name: str | None = None,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        proc: Path = Path("/proc"),
        handlers: dict[str, Callable[[Ctx, dict[str, Any]], dict[str, Any]]] | None = None,
        is_trading: Callable[[date], bool] | None = None,
    ) -> None:
        self.engine, self.settings, self.cfg, self.schedule = engine, settings, cfg, schedule
        self.name = (name or default_name())[:64]
        self.now, self.proc = now, proc
        self.handlers = handlers if handlers is not None else HANDLERS
        self.is_trading = is_trading
        self.running: dict[int, Running] = {}
        self.started = now()
        self.last_tick = self.started - SCHEDULE_GRACE
        self.last_beat = datetime.min.replace(tzinfo=UTC)
        self.last_recover = datetime.min.replace(tzinfo=UTC)
        self.waiting: dict[str, str] = {}
        self.state = "running"
        self.has_research = False
        self.research_check = self.started

    # -- one iteration ---------------------------------------------------------------------
    def step(self) -> list[int]:
        """Heartbeat, reap, recover, schedule, claim. Returns the ids started this step."""
        now = self.now()
        if now - self.last_beat >= timedelta(seconds=self.cfg.worker.heartbeat_s):
            self._heartbeat(now)
        self._reap()
        if now - self.last_recover >= timedelta(seconds=self.cfg.worker.lease_s // 2):
            queue.recover(self.engine, self.cfg, now)
            self.last_recover = now
        if self.schedule is not None and self.state == "running":
            if self.is_trading is None:
                self.is_trading = scheduler.default_is_trading()
            scheduler.tick(self.engine, self.cfg, self.schedule, self.last_tick, now,
                           self.is_trading)  # fmt: skip
            self.last_tick = now
        if self.state == "running":
            self._research(now)
        started: list[int] = []
        while self.state == "running" and len(self.running) < self.cfg.worker.slots:
            allowed = self._reserve(self._allowed())
            job = queue.claim(self.engine, self.cfg, self.name, now, allowed)
            if job is None:
                break
            started.append(job.id)
            self._start(job)
        self._report(now)
        return started

    def _allowed(self) -> list[str]:
        try:
            snap: resources.Snapshot | None = resources.read(self.proc)
        except (OSError, ValueError):
            snap = None
        self.waiting = {}
        ok: list[str] = []
        for name, c in self.cfg.classes.items():
            why = resources.gate(snap, c.max_load_per_cpu, c.min_mem_mb)
            if why is None:
                ok.append(name)
            else:
                self.waiting[name] = why
        return ok

    def _reserve(self, allowed: list[str]) -> list[str]:
        """Keep the last free slot for the reserved class (position monitoring)."""
        keep = self.cfg.worker.reserved
        if keep is None or self.cfg.worker.slots - len(self.running) > 1:
            return allowed
        if any(r.job.klass == keep for r in self.running.values()):
            return allowed
        return [c for c in allowed if c == keep]

    def _research(self, now: datetime) -> None:
        """Move the live research session forward. A failure here never stops other jobs."""
        if not self.has_research:
            if now < self.research_check:
                return
            self.research_check = now + timedelta(minutes=5)
            self.has_research = inspect(self.engine).has_table(
                adb.ResearchSession.__tablename__, schema=adb.SCHEMA
            )
            if not self.has_research:  # migration 0014 has not run yet
                return
        try:
            research.advance(self.engine, self.cfg, now)
        except Exception as e:
            log.warning("research session step failed: %s", type(e).__name__)

    def _heartbeat(self, now: datetime) -> None:
        for r in list(self.running.values()):
            if queue.heartbeat(self.engine, self.cfg, r.job.id, self.name, now, r.progress, r.note):
                r.stop.set()
        self.last_beat = now

    def _reap(self) -> None:
        for jid, r in list(self.running.items()):
            if r.thread is not None and not r.thread.is_alive():
                del self.running[jid]

    def _start(self, job: queue.Claimed) -> None:
        r = Running(job)
        r.thread = threading.Thread(target=self._execute, args=(r,), name=f"job-{job.id}",
                                    daemon=True)  # fmt: skip
        self.running[job.id] = r
        r.thread.start()

    def _execute(self, r: Running) -> None:
        def progress(pct: int, note: str) -> bool:
            r.progress, r.note = pct, note
            return r.stop.is_set()

        ctx = Ctx(self.engine, self.settings, self.cfg, self.now, progress)
        fn = self.handlers.get(r.job.kind)
        try:
            if fn is None:
                raise ValueError(f"no handler for {r.job.kind}")
            result = fn(ctx, r.job.payload)
            queue.finish(self.engine, r.job.id, self.name, self.now(), result)
            r.outcome = "done"
        except JobStopped:
            r.outcome = queue.fail(self.engine, self.cfg, r.job.id, self.name, self.now(),
                                   "stopped on request") or "lost"  # fmt: skip
        except Exception as e:  # a job failure must never stop the worker
            msg = SECRETISH.sub("[redacted]", f"{type(e).__name__}: {e}")
            log.warning("job %s (%s) failed: %s", r.job.id, r.job.kind, type(e).__name__)
            r.outcome = queue.fail(self.engine, self.cfg, r.job.id, self.name, self.now(),
                                   msg) or "lost"  # fmt: skip

    def _report(self, now: datetime) -> None:
        note = "; ".join(f"{k}: {v}" for k, v in sorted(self.waiting.items()))[:200]
        with Session(self.engine) as s, s.begin():
            s.merge(
                adb.JobWorker(name=self.name, started_at=self.started, heartbeat_at=now,
                              state=self.state, running=len(self.running), note=note)
            )  # fmt: skip

    # -- loop --------------------------------------------------------------------------------
    def run(self, stop: threading.Event) -> None:
        queue.recover(self.engine, self.cfg, self.now())
        while not stop.is_set():
            try:
                self.step()
            except Exception as e:  # DB blips: log, wait, try again
                log.warning("worker step failed: %s", type(e).__name__)
            stop.wait(self.cfg.worker.poll_s)
        self.drain()

    def drain(self) -> None:
        """Stop claiming; wait ``drain_s`` for running jobs; hand the rest back to the queue."""
        self.state = "draining"
        self._report(self.now())
        deadline = threading.Event()
        timer = threading.Timer(self.cfg.worker.drain_s, deadline.set)
        timer.start()
        try:
            for r in list(self.running.values()):
                while r.thread is not None and r.thread.is_alive() and not deadline.is_set():
                    r.thread.join(timeout=0.5)
        finally:
            timer.cancel()
        for r in list(self.running.values()):
            if r.thread is not None and r.thread.is_alive():
                r.stop.set()
                queue.release(self.engine, r.job.id, self.name)
        self.state = "stopped"
        self._report(self.now())

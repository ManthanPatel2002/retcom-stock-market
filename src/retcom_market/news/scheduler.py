"""Async scheduler: one loop per job, isolated failures, backoff, circuit breaker, active window.

Active window (default 08:00-17:00 Asia/Kolkata): each job runs at its own interval.
Outside it, jobs slow down to ``off_hours_interval_s`` so overnight global news is still
collected; at the window start every job runs at once (the morning catch-up).
``always_on=True`` ignores the window (24/7 at full speed).
"""

from __future__ import annotations

import asyncio
import logging
import random
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from retcom_market.news.config import ScheduleConfig

log = logging.getLogger("retcom.news.scheduler")


@dataclass(frozen=True, slots=True)
class Job:
    name: str
    interval_s: int
    run: Callable[[], Awaitable[object]]
    window_bound: bool = True  # slow down outside the active window


@dataclass(frozen=True, slots=True)
class ActiveWindow:
    start: time
    end: time
    tz: ZoneInfo

    @classmethod
    def from_config(cls, cfg: ScheduleConfig) -> ActiveWindow:
        return cls(cfg.active_start, cfg.active_end, ZoneInfo(cfg.timezone))

    def is_active(self, now: datetime) -> bool:
        local = now.astimezone(self.tz).time()
        return self.start <= local < self.end

    def seconds_until_start(self, now: datetime) -> float:
        local = now.astimezone(self.tz)
        start = datetime.combine(local.date(), self.start, tzinfo=self.tz)
        if local >= start:
            start = datetime.combine(local.date() + timedelta(days=1), self.start, tzinfo=self.tz)
        return (start - local).total_seconds()


def next_delay(
    job: Job,
    *,
    failures: int,
    now: datetime,
    window: ActiveWindow,
    cfg: ScheduleConfig,
    always_on: bool,
    rand: Callable[[], float] = random.random,
) -> float:
    """Seconds until the job's next run (pure; unit-tested)."""
    base = float(job.interval_s)
    if failures >= cfg.circuit_after_failures:
        base = float(cfg.max_backoff_s)
    elif failures > 0:
        base = min(job.interval_s * 2.0**failures, float(cfg.max_backoff_s))
    jitter = 1 + cfg.jitter * (2 * rand() - 1)
    delay = base * jitter
    if always_on or not job.window_bound or window.is_active(now):
        return max(1.0, delay)
    off = max(delay, float(cfg.off_hours_interval_s))
    # wake exactly at the window start for the morning catch-up
    return max(1.0, min(off, window.seconds_until_start(now)))


Waiter = Callable[[float], Awaitable[bool]]  # returns True when shutdown was requested


class Scheduler:
    def __init__(
        self,
        jobs: Sequence[Job],
        cfg: ScheduleConfig,
        *,
        always_on: bool = False,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        waiter: Waiter | None = None,
    ) -> None:
        self._jobs = tuple(jobs)
        self._cfg = cfg
        self._window = ActiveWindow.from_config(cfg)
        self._always_on = always_on
        self._now = now
        self._stop = asyncio.Event()
        self._waiter = waiter or self._wait_or_stop
        self.failures: dict[str, int] = {j.name: 0 for j in self._jobs}
        self.runs: dict[str, int] = {j.name: 0 for j in self._jobs}

    def stop(self) -> None:
        self._stop.set()

    async def _wait_or_stop(self, delay: float) -> bool:
        try:
            await asyncio.wait_for(self._stop.wait(), timeout=delay)
        except TimeoutError:
            return False
        return True

    async def _run_once(self, job: Job) -> None:
        self.runs[job.name] += 1
        try:
            await asyncio.wait_for(job.run(), timeout=self._cfg.job_timeout_s)
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # isolation: one failing job never stops the others
            self.failures[job.name] += 1
            n = self.failures[job.name]
            level = logging.ERROR if n >= self._cfg.circuit_after_failures else logging.WARNING
            log.log(
                level,
                "job_failed",
                extra={
                    "job": job.name,
                    "error": getattr(exc, "kind", type(exc).__name__),
                    "consecutive_failures": n,
                    "circuit_open": n >= self._cfg.circuit_after_failures,
                },
            )
        else:
            if self.failures[job.name]:
                log.info("job_recovered", extra={"job": job.name})
            self.failures[job.name] = 0

    async def _loop(self, job: Job) -> None:
        while not self._stop.is_set():
            await self._run_once(job)
            delay = next_delay(
                job,
                failures=self.failures[job.name],
                now=self._now(),
                window=self._window,
                cfg=self._cfg,
                always_on=self._always_on,
            )
            if await self._waiter(delay):
                return

    async def run(self) -> None:
        log.info(
            "scheduler_start",
            extra={
                "jobs": len(self._jobs),
                "always_on": self._always_on,
                "window": f"{self._cfg.active_start}-{self._cfg.active_end} {self._cfg.timezone}",
            },
        )
        await asyncio.gather(*(self._loop(j) for j in self._jobs))
        log.info("scheduler_stopped")

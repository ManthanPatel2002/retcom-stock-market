"""Run specialist jobs concurrently with a timeout, a concurrency limit and cancellation.

A job that raises, times out, is cancelled, or returns a result for another agent/instrument becomes
an empty ``failed``/``timeout``/``cancelled`` result with a safe error code (no message, no stack
trace). Note: a timed-out job's thread is not killed (Python cannot); adapters are short and pure.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from pydantic import ValidationError

from retcom_market.specialists.contract import (
    ErrorCode,
    SpecialistId,
    SpecialistResult,
    Status,
    empty,
)

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Job:
    agent: SpecialistId
    instrument: str
    fn: Callable[[], SpecialistResult]


def utcnow() -> datetime:
    return datetime.now(UTC)


async def run_jobs(
    jobs: Sequence[Job],
    *,
    timeout_s: float,
    max_concurrency: int,
    cancel: asyncio.Event | None = None,
    clock: Callable[[], datetime] = utcnow,
) -> list[SpecialistResult]:
    """Results in the order of ``jobs``. Never raises for a job failure."""
    if timeout_s <= 0 or max_concurrency < 1:
        raise ValueError("timeout_s must be > 0 and max_concurrency >= 1")
    sem = asyncio.Semaphore(max_concurrency)

    def done(j: Job, status: Status, started: datetime, code: ErrorCode) -> SpecialistResult:
        return empty(j.agent, j.instrument, status, started, max(clock(), started), error_code=code)

    async def one(j: Job) -> SpecialistResult:
        started = clock()
        async with sem:
            if cancel is not None and cancel.is_set():
                return done(j, "cancelled", started, "cancelled")
            try:
                res = await asyncio.wait_for(asyncio.to_thread(j.fn), timeout_s)
            except TimeoutError:
                log.warning("specialist %s timed out after %ss", j.agent, timeout_s)
                return done(j, "timeout", started, "timeout")
            except ValidationError:
                log.warning("specialist %s produced an invalid result", j.agent)
                return done(j, "failed", started, "invalid_output")
            except Exception as e:  # any adapter bug: reported as a failed result, never raised
                log.warning("specialist %s failed: %s", j.agent, type(e).__name__)
                return done(j, "failed", started, "internal_error")
        if res.agent != j.agent or res.instrument != j.instrument:
            log.warning("specialist %s returned a result for another job", j.agent)
            return done(j, "failed", started, "invalid_output")
        return res.model_copy(update={"started_at": started, "finished_at": max(clock(), started)})

    return list(await asyncio.gather(*(one(j) for j in jobs)))

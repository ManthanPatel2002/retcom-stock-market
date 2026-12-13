from __future__ import annotations

import asyncio
import threading
import time
from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from retcom_market.specialists.contract import SpecialistResult, empty
from retcom_market.specialists.runner import Job, run_jobs

T = datetime(2026, 12, 13, tzinfo=UTC)


def good(agent: str = "news-trader", inst: str = "X") -> SpecialistResult:
    return empty(agent, inst, "insufficient_data", T, T, missing=("x",))  # type: ignore[arg-type]


def run(jobs: list[Job], **kw: object) -> list[SpecialistResult]:
    args: dict[str, object] = {"timeout_s": 1.0, "max_concurrency": 2, **kw}
    return asyncio.run(run_jobs(jobs, **args))  # type: ignore[arg-type]


def test_results_keep_order_and_get_real_timestamps() -> None:
    out = run(
        [
            Job("news-trader", "X", good),
            Job("technical-trader", "X", lambda: good("technical-trader")),
        ]
    )
    assert [r.agent for r in out] == ["news-trader", "technical-trader"]
    assert all(r.finished_at >= r.started_at and r.started_at > T for r in out)


def test_failures_become_safe_results() -> None:
    def boom() -> SpecialistResult:
        raise RuntimeError("secret detail")

    def invalid() -> SpecialistResult:
        return SpecialistResult.model_validate({"agent": "news-trader"})  # raises ValidationError

    def slow() -> SpecialistResult:
        time.sleep(0.5)
        return good()

    out = run(
        [
            Job("news-trader", "X", boom),
            Job("news-trader", "X", invalid),
            Job("news-trader", "X", slow),
            Job("option-trader", "X", good),
        ],
        timeout_s=0.1,
    )
    assert [(r.status, r.error_code) for r in out] == [
        ("failed", "internal_error"),
        ("failed", "invalid_output"),
        ("timeout", "timeout"),
        ("failed", "invalid_output"),  # result for another agent
    ]
    assert all(not r.facts and r.view is None for r in out)
    assert "secret" not in str([r.model_dump() for r in out])


def test_cancel_and_concurrency_limit() -> None:
    ev = asyncio.Event()
    ev.set()
    assert run([Job("news-trader", "X", good)], cancel=ev)[0].status == "cancelled"
    active, peak = 0, 0
    lock = threading.Lock()

    def tracked() -> SpecialistResult:
        nonlocal active, peak
        with lock:
            active += 1
            peak = max(peak, active)
        time.sleep(0.05)
        with lock:
            active -= 1
        return good()

    run([Job("news-trader", "X", tracked) for _ in range(6)], max_concurrency=2)
    assert peak <= 2
    with pytest.raises(ValueError):
        run([], timeout_s=0)
    with pytest.raises(ValidationError):
        good("bad-agent")

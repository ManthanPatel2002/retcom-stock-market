import asyncio
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from retcom_market.news.config import ScheduleConfig
from retcom_market.news.scheduler import ActiveWindow, Job, Scheduler, next_delay

IST = ZoneInfo("Asia/Kolkata")
CFG = ScheduleConfig(jitter=0.0)
WINDOW = ActiveWindow.from_config(CFG)


async def _noop() -> None:
    return None


JOB = Job("source:x", 120, _noop)


def at(hour: int, minute: int = 0, day: int = 7) -> datetime:
    return datetime(2026, 12, day, hour, minute, tzinfo=IST)


def delay(
    failures: int = 0, now: datetime | None = None, *, job: Job = JOB, always: bool = False
) -> float:
    return next_delay(
        job,
        failures=failures,
        now=now or at(10),
        window=WINDOW,
        cfg=CFG,
        always_on=always,
        rand=lambda: 0.5,
    )


def test_window_edges():
    assert WINDOW.is_active(at(8)) and WINDOW.is_active(at(16, 59))
    assert not WINDOW.is_active(at(17)) and not WINDOW.is_active(at(7, 59))
    assert WINDOW.is_active(at(10).astimezone(UTC))  # any input tz


def test_seconds_until_start():
    assert WINDOW.seconds_until_start(at(7, 30)) == 1800
    assert WINDOW.seconds_until_start(at(17)) == 15 * 3600


def test_interval_inside_window():
    assert delay() == 120


def test_exponential_backoff_capped():
    assert [delay(f) for f in (1, 2, 3)] == [240, 480, 960]
    assert delay(4) == 1800  # 1920 capped at max_backoff_s


def test_circuit_breaker_after_threshold():
    assert delay(CFG.circuit_after_failures) == CFG.max_backoff_s
    assert delay(50) == CFG.max_backoff_s


def test_off_hours_slow_down():
    assert delay(now=at(22)) == CFG.off_hours_interval_s


def test_off_hours_wakes_at_window_start_for_catch_up():
    assert delay(now=at(7, 50)) == 600  # 10 minutes to 08:00, less than 30 min off-hours interval


def test_always_on_and_unbound_jobs_ignore_window():
    assert delay(now=at(22), always=True) == 120
    assert delay(now=at(22), job=Job("calendar", 86_400, _noop, window_bound=False)) == 86_400


def test_jitter_range():
    cfg = ScheduleConfig(jitter=0.1)
    lo = next_delay(
        JOB, failures=0, now=at(10), window=WINDOW, cfg=cfg, always_on=False, rand=lambda: 0.0
    )
    hi = next_delay(
        JOB, failures=0, now=at(10), window=WINDOW, cfg=cfg, always_on=False, rand=lambda: 1.0
    )
    assert (lo, hi) == pytest.approx((108, 132))


async def test_failing_job_does_not_stop_others_and_backs_off():
    calls = {"good": 0, "bad": 0}
    waits: dict[str, list[float]] = {"good": [], "bad": []}

    async def good() -> None:
        calls["good"] += 1

    async def bad() -> None:
        calls["bad"] += 1
        raise RuntimeError("boom")

    current = {"name": ""}

    def job(name, fn):
        async def run() -> None:
            current["name"] = name
            await fn()

        return Job(name, 120, run)

    sched: Scheduler

    async def waiter(d: float) -> bool:
        waits[current["name"]].append(d)
        await asyncio.sleep(0)
        return sum(calls.values()) >= 12

    sched = Scheduler([job("good", good), job("bad", bad)], CFG, now=lambda: at(10), waiter=waiter)
    await sched.run()
    assert calls["good"] >= 5 and calls["bad"] >= 5
    assert sched.failures == {"good": 0, "bad": calls["bad"]}
    assert waits["good"][0] == 120
    assert waits["bad"][:3] == [240, 480, 960]


async def test_job_timeout_counts_as_failure():
    async def slow() -> None:
        await asyncio.sleep(10)

    async def waiter(d: float) -> bool:
        return True

    sched = Scheduler([Job("slow", 120, slow)], ScheduleConfig(job_timeout_s=5), waiter=waiter)
    sched._cfg = sched._cfg.model_copy(
        update={"job_timeout_s": 0}
    )  # validated config forbids 0; test only
    await sched.run()
    assert sched.failures["slow"] == 1


async def test_stop_ends_loop():
    sched = Scheduler([Job("x", 120, _noop)], CFG, now=lambda: at(10))
    task = asyncio.create_task(sched.run())
    await asyncio.sleep(0.01)
    sched.stop()
    await asyncio.wait_for(task, timeout=1)
    assert sched.runs["x"] == 1


def test_config_rejects_inverted_window():
    with pytest.raises(ValueError):
        ScheduleConfig(active_start=at(17).time(), active_end=at(8).time())


def test_daylight_independent_ist():
    # IST has no DST: 08:00 IST is always 02:30 UTC
    assert WINDOW.is_active(datetime(2027, 7, 1, 2, 30, tzinfo=UTC))
    assert not WINDOW.is_active(datetime(2027, 7, 1, 2, 29, tzinfo=UTC) - timedelta(seconds=1))

"""Worker loop with fake handlers and a fake /proc: runs, retries, resource gate, cancel,
drain, schedule ticks, worker row. Plus the backtest argv (no shell, bounded)."""

from __future__ import annotations

import sys
import threading
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from retcom_market.advisor import db as adb
from retcom_market.jobs import queue
from retcom_market.jobs.config import ScheduleCfg, load_jobs
from retcom_market.jobs.handlers import BacktestP, Ctx, JobStopped, backtest_argv, validate_payload
from retcom_market.jobs.worker import Worker
from retcom_market.md.settings import MdSettings

CFG = load_jobs()
T0 = datetime(2026, 12, 18, 10, 0, tzinfo=UTC)


class Clock:
    def __init__(self) -> None:
        self.t = T0

    def __call__(self) -> datetime:
        return self.t


def fake_proc(tmp: Path, avail_mb: int) -> Path:
    (tmp / "loadavg").write_text("0.05 0.05 0.05 1/100 1\n")
    (tmp / "meminfo").write_text(f"MemTotal: 6000000 kB\nMemAvailable: {avail_mb * 1024} kB\n")
    return tmp


def wait_idle(w: Worker) -> None:
    for r in list(w.running.values()):
        assert r.thread is not None
        r.thread.join(timeout=10)
    w._reap()


def job(engine: Engine, jid: int) -> adb.Job:
    with Session(engine) as s:
        j = s.get(adb.Job, jid)
        assert j is not None
        return j


def make(engine: Engine, tmp: Path, handlers: dict[str, Any], avail_mb: int = 4000,
         schedule: ScheduleCfg | None = None, clock: Clock | None = None) -> Worker:  # fmt: skip
    return Worker(engine, MdSettings(), CFG, schedule, name="test-worker", now=clock or Clock(),
                  proc=fake_proc(tmp, avail_mb), handlers=handlers,
                  is_trading=lambda d: d.weekday() < 5)  # fmt: skip


def test_runs_a_job_and_records_the_worker(clean: Engine, tmp_path: Path) -> None:
    seen: list[dict[str, Any]] = []

    def ok(ctx: Ctx, p: dict[str, Any]) -> dict[str, Any]:
        seen.append(p)
        ctx.check(50, "halfway")
        return {"n": 1}

    jid = queue.enqueue(clean, CFG, "universe", {"day": "2026-12-17"}, now=T0, requested_by="t")
    w = make(clean, tmp_path, {"universe": ok})
    assert w.step() == [jid]
    wait_idle(w)
    row = job(clean, jid)  # type: ignore[arg-type]
    assert (row.status, row.result, row.progress) == ("done", {"n": 1}, 100)
    assert seen == [{"day": "2026-12-17"}]
    with Session(clean) as s:
        wr = s.get(adb.JobWorker, "test-worker")
        assert wr is not None and wr.state == "running"


def test_failure_is_retried_with_backoff_and_secrets_are_redacted(
    clean: Engine, tmp_path: Path
) -> None:
    def boom(ctx: Ctx, p: dict[str, Any]) -> dict[str, Any]:
        raise RuntimeError("cannot reach postgresql+psycopg://u:pw@db/x")

    jid = queue.enqueue(clean, CFG, "prune", now=T0, requested_by="t")
    w = make(clean, tmp_path, {"prune": boom})
    w.step()
    wait_idle(w)
    row = job(clean, jid)  # type: ignore[arg-type]
    assert row.status == "queued" and row.attempts == 1
    assert "pw@" not in row.error and "[redacted]" in row.error


def test_resource_gate_holds_heavy_classes_only(clean: Engine, tmp_path: Path) -> None:
    done: list[str] = []
    h = {k: (lambda ctx, p, k=k: done.append(k) or {}) for k in ("backtest", "provider_health")}
    bt = queue.enqueue(clean, CFG, "backtest", {"strategy_id": "tech_pullback"}, now=T0,
                       requested_by="t")  # fmt: skip
    queue.enqueue(clean, CFG, "provider_health", now=T0, requested_by="t")
    w = make(clean, tmp_path, h, avail_mb=600)  # below backtest's 1200 MB, above monitor's
    w.step()
    wait_idle(w)
    assert done == ["provider_health"]
    assert job(clean, bt).status == "queued"  # type: ignore[arg-type]
    assert "backtest" in w.waiting and "memory" in w.waiting["backtest"]


def test_cancel_reaches_a_running_job(clean: Engine, tmp_path: Path) -> None:
    started = threading.Event()

    def slow(ctx: Ctx, p: dict[str, Any]) -> dict[str, Any]:
        started.set()
        for _ in range(200):
            ctx.check(10, "working")
            time.sleep(0.02)
        return {}

    clock = Clock()
    jid = queue.enqueue(clean, CFG, "coverage_refresh", now=T0, requested_by="t")
    w = make(clean, tmp_path, {"coverage_refresh": slow}, clock=clock)
    w.step()
    assert started.wait(5)
    queue.cancel(clean, jid, T0)  # type: ignore[arg-type]
    clock.t += timedelta(seconds=CFG.worker.heartbeat_s)
    w.step()  # heartbeat sees the request and stops the handler
    wait_idle(w)
    assert job(clean, jid).status == "cancelled"  # type: ignore[arg-type]


def test_drain_hands_back_unfinished_jobs(clean: Engine, tmp_path: Path) -> None:
    gate = threading.Event()

    def stuck(ctx: Ctx, p: dict[str, Any]) -> dict[str, Any]:
        gate.wait(5)
        if ctx.progress(0, ""):
            raise JobStopped("stop")
        return {}

    jid = queue.enqueue(clean, CFG, "prune", now=T0, requested_by="t")
    w = make(clean, tmp_path, {"prune": stuck})
    w.cfg = CFG.model_copy(update={"worker": CFG.worker.model_copy(update={"drain_s": 0})})
    w.step()
    w.drain()
    gate.set()
    wait_idle(w)
    row = job(clean, jid)  # type: ignore[arg-type]
    assert row.status == "queued" and row.attempts == 0 and row.worker == ""


def test_schedule_tick_queues_each_slot_once(clean: Engine, tmp_path: Path) -> None:
    sch = ScheduleCfg.model_validate(
        {"job": [{"name": "eod", "kind": "scan_eod", "at": "15:35", "days": "trading"}]}
    )
    clock = Clock()  # 10:00 UTC = 15:30 IST on a Friday
    w = make(clean, tmp_path, {}, avail_mb=10, schedule=sch, clock=clock)  # gate: claims nothing
    w.step()
    clock.t += timedelta(minutes=10)
    w.step()
    w.last_tick -= timedelta(hours=1)  # a restart re-reads an old window
    w.step()
    with Session(clean) as s:
        keys = s.scalars(select(adb.Job.dedupe_key)).all()
    assert keys == ["sched:eod:2026-12-18T15:35"]


def test_backtest_argv_is_bounded_and_shell_free() -> None:
    p = BacktestP(strategy_id="tech_pullback", params=["rsi_low=40"], save=False)
    argv = backtest_argv(p, CFG)
    assert argv[1:3] == ["-n", str(CFG.classes["backtest"].nice)]
    assert any(a.startswith("--as=") for a in argv)
    tail = argv[argv.index("retcom_market.strategies") :]
    assert tail == ["retcom_market.strategies", "backtest", "--id", "tech_pullback",
                    "--walk-forward", "--resume", "--param", "rsi_low=40", "--no-save"]  # fmt: skip


@pytest.mark.parametrize(
    ("kind", "payload"),
    [
        ("backtest", {"strategy_id": "tech_pullback", "params": ["x=1;rm -rf /"]}),
        ("backtest", {"strategy_id": "../../etc"}),
        ("backtest", {"strategy_id": "tech_pullback", "shell": True}),
        ("scan_eod", {"day": "yesterday"}),
        ("prune", {"anything": 1}),
    ],
)
def test_bad_payloads_are_refused(kind: str, payload: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        validate_payload(kind, payload)


def test_provider_health_summary_counts_ok_and_failed(
    clean: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    from retcom_market.gateway import cli
    from retcom_market.jobs import handlers

    async def fake(_s: MdSettings) -> list[dict[str, Any]]:
        return [
            {"name": "hist_db", "ok": True, "securities": 1},
            {"name": "yahoo", "ok": False, "code": "timeout"},
        ]

    monkeypatch.setattr(cli, "_health", fake)
    ctx = Ctx(clean, MdSettings(), CFG, Clock(), lambda _p, _n: False)
    assert handlers.provider_health(ctx, {}) == {
        "providers": 2,
        "ok": 1,
        "failed": {"yahoo": "timeout"},
    }


def test_the_last_slot_is_kept_for_watching_positions(clean: Engine, tmp_path: Path) -> None:
    gate = threading.Event()

    def slow(ctx: Ctx, p: dict[str, Any]) -> dict[str, Any]:
        gate.wait(10)
        return {}

    slots, other = CFG.worker.slots, "coverage_refresh"
    many = {k: c.model_copy(update={"concurrency": slots}) for k, c in CFG.classes.items()}
    wide = CFG.model_copy(update={"classes": many})
    w = make(clean, tmp_path, {other: slow, "paper_update": slow})
    w.cfg = wide
    for i in range(slots + 1):
        queue.enqueue(clean, wide, other, now=T0, requested_by="t", dedupe_key=f"k{i}")
    try:
        w.step()
        assert len(w.running) == slots - 1  # other work never fills the worker
        jid = queue.enqueue(clean, wide, "paper_update", now=T0, requested_by="t")
        assert w.step() == [jid]
    finally:
        gate.set()
        wait_idle(w)


def test_paper_jobs_call_the_existing_engine(
    clean: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from retcom_market.advisor import cli
    from retcom_market.agents import review, service
    from retcom_market.jobs.handlers import HANDLERS

    calls: list[object] = []
    monkeypatch.setattr(cli, "update_paper", lambda s: [{"id": "a"}, {"id": "b", "note": "none"}])
    monkeypatch.setattr(review, "review", lambda s, now, apply: calls.append(apply) or {
        "items": [{"strategy": "x", "action": "suspended"}, {"strategy": "y"}]})  # fmt: skip
    monkeypatch.setattr(service, "drawdown_guard", lambda s, cfg, now: ["news-trader"])
    ids = [queue.enqueue(clean, CFG, k, now=T0, requested_by="t")
           for k in ("paper_update", "paper_guard")]  # fmt: skip
    w = make(clean, tmp_path, {k: HANDLERS[k] for k in ("paper_update", "paper_guard")})
    for _ in ids:
        w.step()
        wait_idle(w)
    up, guard = (job(clean, i) for i in ids if i is not None)
    assert up.result == {"changes": 2, "no_price_data": 1}
    assert calls == [True] and guard.result["paused_agents"] == ["news-trader"]
    assert guard.result["actions"] == [{"strategy": "x", "action": "suspended"}]


def test_a_paper_update_that_fails_changes_nothing(
    clean: Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from retcom_market.advisor import cli
    from retcom_market.jobs.handlers import HANDLERS

    def broken(s: Session) -> list[dict[str, str]]:
        s.add(adb.JobWorker(name="half-done", state="running", started_at=T0, heartbeat_at=T0))
        s.flush()
        raise RuntimeError("bars missing")

    monkeypatch.setattr(cli, "update_paper", broken)
    jid = queue.enqueue(clean, CFG, "paper_update", now=T0, requested_by="t")
    w = make(clean, tmp_path, {"paper_update": HANDLERS["paper_update"]})
    w.step()
    wait_idle(w)
    assert job(clean, jid).status == "queued"  # type: ignore[arg-type]  # tried again later
    with Session(clean) as s:
        assert s.get(adb.JobWorker, "half-done") is None


def test_a_bounded_process_can_load_polars(clean: Engine) -> None:
    """The real limits and the real library: an abort here means every backtest would abort."""
    from retcom_market.jobs.handlers import bounded_argv, run_bounded

    code = "import polars as pl; print(pl.DataFrame({'a': [1, 2]}).lazy().sum().collect().item())"
    ctx = Ctx(clean, MdSettings(), CFG, lambda: T0, lambda _p, _n: False)
    out = run_bounded(ctx, bounded_argv(CFG, "backtest", [sys.executable, "-c", code]), 50, "x")
    assert out == ["3"]

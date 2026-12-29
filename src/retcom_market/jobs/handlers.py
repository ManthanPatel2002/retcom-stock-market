"""What each job kind does. Handlers reuse the existing code (scanner, coverage, gateway,
strategies CLI) and return a small JSON-safe result. Payloads are validated here: a job row
is data, never code, and only these kinds exist."""

from __future__ import annotations

import asyncio
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from collections import deque
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from datetime import time as dtime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from retcom_market.jobs import queue
from retcom_market.jobs.config import JobsCfg
from retcom_market.md.settings import MdSettings

ParamKV = Annotated[str, Field(pattern=r"^[a-z_][a-z0-9_]{0,39}=[A-Za-z0-9_.:-]{1,40}$")]
StrategyId = Annotated[str, Field(pattern=r"^[a-z0-9_]{2,40}$")]
MIN_CURRENT_PCT = 90  # share of symbols with today's bar before the evening scan
OUTPUT_TAIL = 40  # lines of backtest output kept in the result
POLL_S = 1.0


class JobStopped(RuntimeError):
    """Cancel requested (or the lease was lost) while the handler ran."""


@dataclass
class Ctx:
    engine: Engine
    settings: MdSettings
    cfg: JobsCfg
    now: Callable[[], datetime]
    progress: Callable[[int, str], bool]  # returns True when the job must stop

    def check(self, pct: int, note: str) -> None:
        if self.progress(pct, note):
            raise JobStopped("stopped on request")


class _P(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ScanP(_P):
    day: date | None = None
    strategies: list[StrategyId] = Field(default_factory=list, max_length=50)
    force: bool = False


class DayP(_P):
    day: date | None = None


class EmptyP(_P):
    pass


class PaperScanP(_P):
    when: Literal["daily", "intraday"]


class VersionTestP(_P):
    strategy_id: StrategyId
    version: Annotated[int, Field(ge=1, le=10_000)]
    universe: Literal["fo", "wide", "real_options"] = "fo"


class BacktestP(_P):
    strategy_id: StrategyId
    walk_forward: bool = True
    start: date | None = None
    end: date | None = None
    params: list[ParamKV] = Field(default_factory=list, max_length=20)
    save: bool = True


def _ist_today(ctx: Ctx) -> date:
    from zoneinfo import ZoneInfo

    return ctx.now().astimezone(ZoneInfo("Asia/Kolkata")).date()


def scan_eod(ctx: Ctx, raw: dict[str, Any]) -> dict[str, Any]:
    from retcom_market.scanner.engine import run_eod
    from retcom_market.strategies.templates import REGISTRY

    p = ScanP.model_validate(raw)
    unknown = [x for x in p.strategies if x not in REGISTRY]
    if unknown:
        raise ValueError(f"unknown strategies {unknown}")
    strats = [REGISTRY[x] for x in p.strategies] or list(REGISTRY.values())
    ctx.check(5, f"scanning {len(strats)} strategies")
    out = run_eod(
        ctx.engine, p.day or _ist_today(ctx), strats, data_dir=ctx.settings.data_dir(),
        now=ctx.now, force=p.force,
    )  # fmt: skip
    from retcom_market.advisor.rules import default_rules
    from retcom_market.gateway.calendar import calendar_status
    from retcom_market.sim.rules import load_rules

    label = calendar_status(load_rules(), default_rules()).label(p.day or _ist_today(ctx))
    return {
        "calendar": label or "verified",
        "strategies": len(out),
        "ok": sum(1 for o in out if o.status == "ok"),
        "skipped": sum(1 for o in out if o.status == "skipped"),
        "moves": _sum_moves(out),
    }


def _sum_moves(out: list[Any]) -> dict[str, int]:
    tot: dict[str, int] = {}
    for o in out:
        for k, v in (o.moves or {}).items():
            tot[k] = tot.get(k, 0) + int(v)
    return tot


def universe(ctx: Ctx, raw: dict[str, Any]) -> dict[str, Any]:
    from retcom_market.scanner import universe as uni

    p = DayP.model_validate(raw)
    day = p.day or _ist_today(ctx)
    ms = uni.build(ctx.engine, day)
    uni.save(ctx.engine, day, ms)
    by: dict[str, int] = {}
    for m in ms:
        by[m.reason] = by.get(m.reason, 0) + 1
    return {"day": day.isoformat(), "by_reason": by}


def opp_monitor(ctx: Ctx, raw: dict[str, Any]) -> dict[str, Any]:
    """Follow published recs for confirmed setups (paper_eligible → entered → exit)."""
    from retcom_market.scanner import events
    from retcom_market.scanner.engine import link_recs

    EmptyP.model_validate(raw)
    sink: list[dict[str, Any]] = []
    with Session(ctx.engine) as s, s.begin():
        moves = link_recs(s, ctx.now(), sink)
    events.publish(sink)
    return {"moves": moves}


def coverage_refresh(ctx: Ctx, raw: dict[str, Any]) -> dict[str, Any]:
    from retcom_market.gateway import coverage

    EmptyP.model_validate(raw)
    return {"rows": coverage.refresh(ctx.engine, ctx.settings.data_dir(), ctx.now)}


def provider_health(ctx: Ctx, raw: dict[str, Any]) -> dict[str, Any]:
    from retcom_market.gateway.cli import _health

    EmptyP.model_validate(raw)
    rows = asyncio.run(_health(ctx.settings))
    failed = {str(r.get("name")): str(r.get("code", "error")) for r in rows if not r.get("ok")}
    return {"providers": len(rows), "ok": len(rows) - len(failed), "failed": failed}


class CalibrationP(_P):
    window_days: Annotated[int, Field(ge=30, le=3650)] | None = 365


def calibration(ctx: Ctx, raw: dict[str, Any]) -> dict[str, Any]:
    from retcom_market.advisor import calibration as cal

    p = CalibrationP.model_validate(raw)
    return cal.run(ctx.engine, ctx.now(), p.window_days)


def prune(ctx: Ctx, raw: dict[str, Any]) -> dict[str, Any]:
    EmptyP.model_validate(raw)
    return queue.prune(ctx.engine, ctx.cfg, ctx.now())


def bounded_argv(cfg: JobsCfg, klass: str, command: Sequence[str]) -> list[str]:
    """``nice`` + ``prlimit --as`` around a command, with the class's limits. No shell."""
    c = cfg.classes[klass]
    nice, prlimit = shutil.which("nice"), shutil.which("prlimit")
    if nice is None or prlimit is None:
        raise RuntimeError("nice/prlimit not found: refusing to run an unbounded process")
    argv = [nice, "-n", str(c.nice)]
    if c.rlimit_as_mb is not None:
        argv += [prlimit, f"--as={c.rlimit_as_mb * 1024 * 1024}", "--"]
    return [*argv, *command]


def backtest_argv(p: BacktestP, cfg: JobsCfg) -> list[str]:
    """``python -m retcom_market.strategies backtest``: every value is a separate, validated
    argv item."""
    argv = [sys.executable, "-m", "retcom_market.strategies", "backtest", "--id", p.strategy_id]
    if p.walk_forward:
        argv += ["--walk-forward", "--resume"]  # a retried job continues from its last window
    if p.start:
        argv += ["--start", p.start.isoformat()]
    if p.end:
        argv += ["--end", p.end.isoformat()]
    for kv in p.params:
        argv += ["--param", kv]
    if not p.save:
        argv.append("--no-save")
    return bounded_argv(cfg, "backtest", argv)


SECRETISH = re.compile(r"(?i)(postgres(ql)?(\+\w+)?://\S+|redis://\S+|api[_-]?key\S*|token\S*)")


# Polars starts threads per CPU core, and each one reserves address space: on a 12-core machine
# that alone hits the ``prlimit --as`` cap and the process aborts before it reads a price.
CHILD_ENV = {"POLARS_MAX_THREADS": "2", "POLARS_ASYNC_THREAD_COUNT": "2", "MALLOC_ARENA_MAX": "2"}


def run_bounded(ctx: Ctx, argv: Sequence[str], timeout: int, note: str) -> list[str]:
    """Run a process to the end and return its last output lines (redacted). Stops it on a cancel
    request or after ``timeout`` seconds."""
    tail: deque[str] = deque(maxlen=OUTPUT_TAIL)
    t0 = time.monotonic()
    proc = subprocess.Popen(  # noqa: S603 - fixed argv, validated values, no shell
        list(argv), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,
        env={**os.environ, **CHILD_ENV},
    )  # fmt: skip

    def read() -> None:
        if proc.stdout is not None:
            for line in proc.stdout:
                tail.append(SECRETISH.sub("[redacted]", line.rstrip())[:300])

    reader = threading.Thread(target=read, daemon=True)
    reader.start()
    try:
        while (rc := proc.poll()) is None:
            elapsed = time.monotonic() - t0
            if elapsed > timeout:
                raise TimeoutError(f"{note}: over {timeout}s")
            ctx.check(min(95, int(elapsed / timeout * 100)), note)
            time.sleep(POLL_S)
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=20)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        reader.join(timeout=5)
    if rc != 0:
        raise RuntimeError(f"process exited {rc}: {tail[-1] if tail else ''}"[:200])
    return list(tail)


def backtest(ctx: Ctx, raw: dict[str, Any]) -> dict[str, Any]:
    from retcom_market.strategies.templates import REGISTRY

    p = BacktestP.model_validate(raw)
    if p.strategy_id not in REGISTRY:
        raise ValueError(f"unknown strategy {p.strategy_id}")
    t0 = time.monotonic()
    timeout = ctx.cfg.classes["backtest"].timeout_s
    tail = run_bounded(ctx, backtest_argv(p, ctx.cfg), timeout, "backtest running")
    return {"strategy_id": p.strategy_id, "exit_code": 0, "output_tail": tail,
            "seconds": round(time.monotonic() - t0, 1)}  # fmt: skip


def research(ctx: Ctx, raw: dict[str, Any]) -> dict[str, Any]:
    from retcom_market.research.stages import run_stage

    return run_stage(ctx, raw)


def paper_update(ctx: Ctx, raw: dict[str, Any]) -> dict[str, Any]:
    """Stops, targets and expiries of open paper trades, on real bars."""
    from retcom_market.advisor.cli import update_paper

    EmptyP.model_validate(raw)
    with Session(ctx.engine) as s, s.begin():
        changes = update_paper(s)
    return {"changes": len(changes), "no_price_data": sum("note" in c for c in changes)}


def paper_guard(ctx: Ctx, raw: dict[str, Any]) -> dict[str, Any]:
    """Safety rules on paper results: Gate 6 scores, drift suspension, drawdown pauses."""
    from retcom_market.advisor.risk import load_risk_config
    from retcom_market.agents import review, service

    EmptyP.model_validate(raw)
    now = ctx.now()
    with Session(ctx.engine) as s, s.begin():
        rv = review.review(s, now, apply=True)
        paused = service.drawdown_guard(s, load_risk_config(), now)
    return {"actions": [x for x in rv["items"] if x.get("action")], "paused_agents": paused}


INTRADAY_LATEST = dtime(10, 45)  # IST: later, the morning setups have already moved


def _bars_through(ctx: Ctx, day: date) -> bool:
    """Is today's final daily bar stored for nearly every symbol?"""
    from retcom_market.md import bulk
    from retcom_market.strategies.data import to_bars
    from retcom_market.strategies.engine import ist_day

    root = ctx.settings.data_dir() / "hist"
    jobs = bulk.universe(ctx.engine)
    current = 0
    for j in jobs:
        bars = to_bars(bulk.load(root, j.exchange, "ONE_DAY", j.token, day - timedelta(days=5),
                                 day))  # fmt: skip
        current += bool(bars) and ist_day(bars[-1]) == day
    return bool(jobs) and current * 100 >= len(jobs) * MIN_CURRENT_PCT


def paper_scan(ctx: Ctx, raw: dict[str, Any]) -> dict[str, Any]:
    """Run every trading strategy on today's market and file its ideas in the paper books. Rules
    only, no AI. Once per day and kind: the late evening slot repeats only a scan that found no
    data. The risk engine and the lifecycle rules decide as always."""
    from sqlalchemy import func, select

    from retcom_market.advisor import db as adb
    from retcom_market.advisor.rules import default_rules
    from retcom_market.agents.scoreboard import SCAN_NOTE, SCAN_TYPES
    from retcom_market.strategies.engine import IST

    p = PaperScanP.model_validate(raw)
    now, day = ctx.now(), _ist_today(ctx)
    if not default_rules().is_trading_day(day):
        return {"when": p.when, "skipped": "the market is closed today"}
    if p.when == "intraday" and now.astimezone(IST).time() > INTRADAY_LATEST:
        return {"when": p.when, "skipped": f"too late: after {INTRADAY_LATEST:%H:%M} IST"}
    midnight = datetime.combine(day, dtime(0), IST)

    def last_run() -> Any:
        r = adb.Run
        q = select(r).where(r.type == SCAN_TYPES[p.when], r.started_at >= midnight,
                            r.status == "ok", r.notes.like(f"{SCAN_NOTE} {p.when}%"))  # fmt: skip
        with Session(ctx.engine, expire_on_commit=False) as s:
            return s.scalars(q.order_by(r.started_at.desc()).limit(1)).first()

    if (done := last_run()) is not None:
        return {"when": p.when, "skipped": "already done today", "run_id": done.id}
    if p.when == "daily" and not _bars_through(ctx, day):
        return {"when": p.when, "skipped": "today's daily prices are not downloaded yet"}
    klass = ctx.cfg.kinds["paper_scan"]
    argv = [sys.executable, "-m", "retcom_market.advisor", "agents", "run", "--when", p.when,
            "--force"]  # fmt: skip
    run_bounded(ctx, bounded_argv(ctx.cfg, klass, argv), ctx.cfg.classes[klass].timeout_s,
                f"{p.when} paper scan")  # fmt: skip
    run = last_run()
    if run is None:
        raise RuntimeError("the paper scan saved no run")
    c, rec = adb.AgentCandidate, adb.Recommendation
    with Session(ctx.engine) as s:
        ideas = s.scalar(select(func.count()).where(c.run_id == run.id)) or 0
        taken = s.scalar(select(func.count()).where(rec.run_id == run.id)) or 0
    return {"when": p.when, "run_id": run.id, "ideas": ideas, "taken": taken, "note": run.notes}


def improve_week(ctx: Ctx, raw: dict[str, Any]) -> dict[str, Any]:
    """Make this week's new versions and queue their backtests (agents/improve.py)."""
    from retcom_market.agents import improve

    EmptyP.model_validate(raw)
    with Session(ctx.engine) as s, s.begin():
        out = improve.plan(s, ctx.now())
    tests = out.pop("tests")
    for t in tests:
        queue.enqueue(
            ctx.engine, ctx.cfg, "version_test",
            {"strategy_id": t.strategy_id, "version": t.version, "universe": t.universe},
            now=ctx.now(), requested_by="improve_week",
            dedupe_key=f"vtest:{t.strategy_id}:{t.version}:{t.universe}",
        )  # fmt: skip
    return {**out, "queued": len(tests)}


def version_test(ctx: Ctx, raw: dict[str, Any]) -> dict[str, Any]:
    """Backtest one version in a bounded process. The locked test window is never read here."""
    from retcom_market.advisor import db as adb
    from retcom_market.strategies.templates import REGISTRY

    p = VersionTestP.model_validate(raw)
    if p.strategy_id not in REGISTRY:
        raise ValueError(f"unknown strategy {p.strategy_id}")

    def metrics() -> dict[str, Any]:
        with Session(ctx.engine) as s:
            row = s.get(adb.StrategyVersion, (p.strategy_id, p.version))
            if row is None:
                raise ValueError(f"unknown version {p.strategy_id} v{p.version}")
            m = row.metrics or {}
            return dict(m) if p.universe == "fo" else dict(m.get(p.universe) or {})

    who = {"strategy_id": p.strategy_id, "version": p.version, "universe": p.universe}
    if metrics().get("evaluated_at"):
        return {**who, "skipped": "already tested"}
    argv = [sys.executable, "-m", "retcom_market.advisor", "strategy", "backtest", "--id",
            p.strategy_id, "--version", str(p.version)]  # fmt: skip
    argv += ["--walk-forward"] if p.universe == "fo" else ["--universe", p.universe]
    run_bounded(ctx, bounded_argv(ctx.cfg, "backtest", argv),
                ctx.cfg.classes["backtest"].timeout_s, "backtest running")  # fmt: skip
    m = metrics()
    if not m.get("evaluated_at"):
        raise RuntimeError("the backtest saved no result")
    oos = m.get("out_of_sample") or {}
    return {**who, "trades": oos.get("trades"), "expectancy_r": oos.get("expectancy_r"),
            "profit_factor": oos.get("profit_factor")}  # fmt: skip


Kind = Literal[
    "scan_eod", "universe", "opp_monitor", "coverage_refresh", "provider_health", "prune",
    "backtest", "calibration", "research_stage", "research_agent", "research_backtest",
    "paper_update", "paper_guard", "paper_scan", "improve_week", "version_test",
]  # fmt: skip
HANDLERS: dict[str, Callable[[Ctx, dict[str, Any]], dict[str, Any]]] = {
    "scan_eod": scan_eod,
    "universe": universe,
    "opp_monitor": opp_monitor,
    "coverage_refresh": coverage_refresh,
    "provider_health": provider_health,
    "prune": prune,
    "backtest": backtest,
    "calibration": calibration,
    "research_stage": research,
    "research_agent": research,
    "research_backtest": research,
    "paper_update": paper_update,
    "paper_guard": paper_guard,
    "paper_scan": paper_scan,
    "improve_week": improve_week,
    "version_test": version_test,
}


def validate_payload(kind: str, raw: dict[str, Any]) -> None:
    """Checked at enqueue time too, so a bad request fails before it is queued."""
    models: dict[str, type[_P]] = {
        "scan_eod": ScanP, "universe": DayP, "backtest": BacktestP, "calibration": CalibrationP,
        "paper_scan": PaperScanP, "version_test": VersionTestP,
    }  # fmt: skip
    if kind.startswith("research_"):
        raise ValueError("research jobs are queued only by a research session")
    models.get(kind, EmptyP).model_validate(raw)


def utcnow() -> datetime:
    return datetime.now(UTC)

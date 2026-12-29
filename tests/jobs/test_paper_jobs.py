"""The unattended jobs: paper scan once a day, weekly versions, bounded version tests."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from sqlalchemy import Engine, select, text
from sqlalchemy.orm import Session

from retcom_market.advisor import db as adb
from retcom_market.advisor import store
from retcom_market.agents import lifecycle
from retcom_market.jobs import handlers, scheduler
from retcom_market.jobs.config import load_jobs, load_schedule
from retcom_market.md.settings import MdSettings
from retcom_market.strategies.base import defaults
from retcom_market.strategies.templates import REGISTRY

MORNING = datetime(2026, 12, 29, 4, 17, tzinfo=UTC)  # Tuesday 09:47 IST
EVENING = datetime(2026, 12, 29, 15, 51, tzinfo=UTC)  # 21:21 IST
SID = "tech_pullback"


@pytest.fixture
def eng(clean: Engine) -> Iterator[Engine]:
    yield clean
    with clean.begin() as c:
        c.execute(text("TRUNCATE advisor.runs, advisor.strategy_versions, advisor.changes CASCADE"))


def ctx(eng: Engine, now: datetime) -> handlers.Ctx:
    return handlers.Ctx(eng, MdSettings(), load_jobs(), lambda: now, lambda _p, _n: False)


@pytest.fixture
def child(eng: Engine, monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    """Stands in for the bounded child process: records its command and saves what it would."""
    calls: list[list[str]] = []

    def run(c: handlers.Ctx, argv: list[str], timeout: int, note: str) -> list[str]:
        calls.append(argv)
        with Session(eng) as s, s.begin():
            if "agents" in argv:
                when = argv[argv.index("--when") + 1]
                rid = store.new_run(s, "intraday" if when == "intraday" else "eod", c.now())
                store.finish_run(s, rid, "ok", f"code-only {when}: 0 published")
            else:
                row = s.get(adb.StrategyVersion, (SID, 1))
                assert row is not None
                m = {"evaluated_at": "x", "out_of_sample": {"trades": 7}}
                wide = "wide" in argv
                row.metrics = {**row.metrics, "wide": m} if wide else {**row.metrics, **m}
        return []

    monkeypatch.setattr(handlers, "run_bounded", run)
    monkeypatch.setattr(handlers, "_bars_through", lambda _c, _d: True)
    return calls


def test_scan_runs_once_a_day_without_ai(eng: Engine, child: list[list[str]]) -> None:
    out = handlers.paper_scan(ctx(eng, MORNING), {"when": "intraday"})
    assert out["ideas"] == 0 and out["run_id"]
    assert child[0][-5:] == ["agents", "run", "--when", "intraday", "--force"]
    again = handlers.paper_scan(ctx(eng, MORNING), {"when": "intraday"})
    assert again["skipped"] == "already done today" and len(child) == 1
    handlers.paper_scan(ctx(eng, EVENING), {"when": "daily"})  # its own slot
    assert len(child) == 2


def test_scan_skips_closed_days_late_mornings_and_missing_prices(
    eng: Engine, child: list[list[str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    for day in (date(2026, 12, 25), date(2027, 1, 26), date(2027, 3, 10)):  # exchange holidays
        now = datetime(day.year, day.month, day.day, 4, 17, tzinfo=UTC)
        assert "closed" in handlers.paper_scan(ctx(eng, now), {"when": "intraday"})["skipped"]
    late = handlers.paper_scan(ctx(eng, EVENING), {"when": "intraday"})
    assert "too late" in late["skipped"]
    monkeypatch.setattr(handlers, "_bars_through", lambda _c, _d: False)
    out = handlers.paper_scan(ctx(eng, EVENING), {"when": "daily"})
    assert "not downloaded" in out["skipped"] and child == []


def test_a_scan_that_saved_nothing_fails(eng: Engine, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(handlers, "run_bounded", lambda *_: [])
    with pytest.raises(RuntimeError, match="saved no run"):
        handlers.paper_scan(ctx(eng, MORNING), {"when": "intraday"})


def test_payloads_are_strict() -> None:
    for kind, bad in (
        ("paper_scan", {"when": "hourly"}),
        ("paper_scan", {}),
        ("version_test", {"strategy_id": "x; rm", "version": 1}),
        ("version_test", {"strategy_id": SID, "version": 0}),
        ("version_test", {"strategy_id": SID, "version": 1, "final": True}),
        ("improve_week", {"x": 1}),
    ):
        with pytest.raises(ValueError):
            handlers.validate_payload(kind, bad)


def test_improve_week_queues_backtests_once(eng: Engine) -> None:
    with Session(eng) as s, s.begin():
        lifecycle.ensure_versions(s, REGISTRY[SID])
        lifecycle.versions(s, SID)[0].metrics = {"evaluated_at": "x"}
        s.flush()
        lifecycle.move(s, SID, 1, "paper", actor="user", note="trial")
    c = ctx(eng, datetime(2026, 12, 26, 14, 30, tzinfo=UTC))
    out = handlers.improve_week(c, {})
    assert [x["version"] for x in out["new"]] == [2, 3] and out["queued"] == 3
    assert handlers.improve_week(c, {})["new"] == []
    with Session(eng) as s:
        jobs = s.scalars(select(adb.Job).where(adb.Job.kind == "version_test")).all()
        assert sorted((j.payload["version"], j.payload["universe"]) for j in jobs) == [
            (1, "wide"), (2, "fo"), (3, "fo"),
        ]  # fmt: skip
        assert {j.klass for j in jobs} == {"backtest"}


def test_version_test_never_reads_the_locked_window(eng: Engine, child: list[list[str]]) -> None:
    with Session(eng) as s, s.begin():
        lifecycle.new_version(s, REGISTRY[SID], defaults(REGISTRY[SID]), status="candidate",
                              note="x")  # fmt: skip
    body = {"strategy_id": SID, "version": 1}
    assert handlers.version_test(ctx(eng, EVENING), body)["trades"] == 7
    assert handlers.version_test(ctx(eng, EVENING), body)["skipped"] == "already tested"
    handlers.version_test(ctx(eng, EVENING), {**body, "universe": "wide"})
    assert len(child) == 2 and "--final" not in child[0] + child[1]
    assert "--walk-forward" in child[0] and child[1][-2:] == ["--universe", "wide"]
    with pytest.raises(ValueError, match="unknown version"):
        handlers.version_test(ctx(eng, EVENING), {"strategy_id": SID, "version": 9})


def test_schedule_covers_every_trading_day() -> None:
    cfg = load_schedule()
    a, b = datetime(2026, 12, 29, 0, tzinfo=UTC), datetime(2026, 12, 29, 18, 29, tzinfo=UTC)
    slots = scheduler.due(cfg, a, b, lambda _d: True)
    got = [(e.payload["when"], f"{t:%H:%M}") for e, t in slots if e.kind == "paper_scan"]
    assert got == [("intraday", "09:46"), ("daily", "21:20"), ("daily", "22:20"),
                   ("daily", "23:40")]  # fmt: skip
    for e in cfg.job:
        handlers.validate_payload(e.kind, dict(e.payload))
    assert Decimal(load_jobs().classes["paper"].priority) < load_jobs().classes["scan"].priority

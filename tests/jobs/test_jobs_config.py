"""jobs.toml / scheduler.toml validation, the /proc resource gate and schedule slots."""

from __future__ import annotations

from datetime import UTC, date, datetime, time
from pathlib import Path

import pytest
from pydantic import ValidationError

from retcom_market.jobs import resources, scheduler
from retcom_market.jobs.config import Entry, JobsCfg, ScheduleCfg, load_jobs, load_schedule
from retcom_market.jobs.handlers import HANDLERS

IST = scheduler.IST


def test_packaged_configs_load_and_every_kind_has_a_handler() -> None:
    cfg = load_jobs()
    sch = load_schedule(None, cfg)
    assert cfg.classes["monitor"].priority < cfg.classes["scan"].priority
    assert cfg.classes["scan"].priority < cfg.classes["backtest"].priority
    assert set(cfg.kinds) - {"calibration"} <= set(HANDLERS)
    assert {e.kind for e in sch.job} <= set(HANDLERS)


@pytest.mark.parametrize(
    "bad",
    [
        {"classes": {"a1": {"priority": 1}}, "kinds": {"k1": "missing"}},
        {"classes": {"a1": {"priority": 1, "colour": "red"}}, "kinds": {}},
        {"classes": {}, "kinds": {}, "worker": {"lease_s": 40, "heartbeat_s": 30}},
        {"classes": {"BAD": {"priority": 1}}, "kinds": {}},
    ],
)
def test_bad_jobs_config_is_refused(bad: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        JobsCfg.model_validate(bad)


@pytest.mark.parametrize(
    "bad",
    [
        {"name": "x1", "kind": "prune"},  # neither at nor every_min
        {"name": "x1", "kind": "prune", "at": "25:00"},
        {"name": "x1", "kind": "prune", "every_min": 15},  # no between
        {"name": "x1", "kind": "prune", "every_min": 15, "between": ["15:00", "09:00"]},
        {"name": "x1", "kind": "prune", "at": "09:00", "days": ["funday"]},
    ],
)
def test_bad_schedule_entry_is_refused(bad: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        Entry.model_validate(bad)


def test_schedule_with_unknown_kind_is_refused(tmp_path: Path) -> None:
    f = tmp_path / "s.toml"
    f.write_text('[[job]]\nname = "x1"\nkind = "place_bets"\nat = "09:00"\n')
    with pytest.raises(ValueError, match="unknown kind"):
        load_schedule(f)


def test_every_min_slots() -> None:
    e = Entry(name="m1", kind="opp_monitor", every_min=15, between=("09:30", "10:00"))
    assert e.times() == [time(9, 30), time(9, 45), time(10, 0)]


def proc(tmp_path: Path, load: str, avail_kb: int, total_kb: int = 6_000_000) -> Path:
    (tmp_path / "loadavg").write_text(f"{load} 0.50 0.40 1/200 999\n")
    (tmp_path / "meminfo").write_text(
        f"MemTotal: {total_kb} kB\nMemFree: 1 kB\nMemAvailable: {avail_kb} kB\n"
    )
    return tmp_path


def test_resource_gate(tmp_path: Path) -> None:
    snap = resources.read(proc(tmp_path, "0.10", 3_000_000))
    assert snap.mem_available_mb == 2929 and snap.mem_total_mb == 5859
    assert resources.gate(snap, 1.0, 1200) is None
    assert "memory" in (resources.gate(snap, 1.0, 4000) or "")
    hot = resources.Snapshot(load1=40.0, cpus=4, mem_total_mb=6000, mem_available_mb=3000)
    assert "load" in (resources.gate(hot, 2.0, 100) or "")
    assert resources.gate(None, 9, 0) == "resources unknown"


def test_unreadable_proc_is_an_error(tmp_path: Path) -> None:
    (tmp_path / "loadavg").write_text("0.1 0.1 0.1 1/1 1\n")
    (tmp_path / "meminfo").write_text("MemTotal: 100 kB\n")
    with pytest.raises(ValueError):
        resources.read(tmp_path)
    with pytest.raises(OSError):
        resources.read(tmp_path / "nope")


def test_due_slots_respect_days_window_and_holidays() -> None:
    cfg = ScheduleCfg.model_validate(
        {"job": [
            {"name": "eod", "kind": "scan_eod", "at": "21:05", "days": "trading"},
            {"name": "wk", "kind": "prune", "at": "03:10", "days": ["sat"]},
            {"name": "mon", "kind": "opp_monitor", "every_min": 30,
             "between": ["09:30", "10:30"], "days": "weekdays"},
        ]}
    )  # fmt: skip
    holiday = date(2026, 12, 25)  # a Friday
    trading = lambda d: d.weekday() < 5 and d != holiday  # noqa: E731
    since = datetime(2026, 12, 24, 21, 5, tzinfo=IST)  # exclusive
    until = datetime(2026, 12, 26, 9, 0, tzinfo=IST)
    got = [(e.name, s.strftime("%a %H:%M")) for e, s in scheduler.due(cfg, since, until, trading)]
    assert got == [
        ("mon", "Fri 09:30"), ("mon", "Fri 10:00"), ("mon", "Fri 10:30"), ("wk", "Sat 03:10"),
    ]  # fmt: skip
    # the same window from UTC inputs gives the same slots
    utc = scheduler.due(cfg, since.astimezone(UTC), until.astimezone(UTC), trading)
    assert [s for _, s in utc] == [s for _, s in scheduler.due(cfg, since, until, trading)]

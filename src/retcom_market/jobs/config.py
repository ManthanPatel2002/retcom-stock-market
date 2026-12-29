"""Validated ``jobs.toml`` and ``scheduler.toml`` (strict: unknown keys fail)."""

from __future__ import annotations

import tomllib
from datetime import time
from functools import lru_cache
from importlib import resources
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Name = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{1,31}$")]
DAY_NAMES = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class WorkerCfg(_Strict):
    slots: Annotated[int, Field(ge=1, le=8)] = 2
    poll_s: Annotated[float, Field(gt=0, le=60)] = 5
    lease_s: Annotated[int, Field(ge=30, le=3600)] = 180
    heartbeat_s: Annotated[int, Field(ge=5, le=600)] = 30
    backoff_base_s: Annotated[int, Field(ge=1, le=3600)] = 60
    backoff_max_s: Annotated[int, Field(ge=1, le=86400)] = 3600
    retention_days: Annotated[int, Field(ge=1, le=3650)] = 30
    drain_s: Annotated[int, Field(ge=0, le=600)] = 60
    reserved: Name | None = None  # the last free slot starts only jobs of this class

    @model_validator(mode="after")
    def _lease_covers_heartbeat(self) -> WorkerCfg:
        if self.lease_s < 2 * self.heartbeat_s:
            raise ValueError("lease_s must be at least twice heartbeat_s")
        return self


class ClassCfg(_Strict):
    priority: Annotated[int, Field(ge=0, le=1000)]
    concurrency: Annotated[int, Field(ge=1, le=8)] = 1
    max_load_per_cpu: Annotated[float, Field(gt=0, le=64)] = 2.0
    min_mem_mb: Annotated[int, Field(ge=0, le=1_000_000)] = 300
    nice: Annotated[int, Field(ge=0, le=19)] = 10
    rlimit_as_mb: Annotated[int, Field(ge=256, le=65536)] | None = None
    timeout_s: Annotated[int, Field(ge=10, le=86400)] = 3600


class JobsCfg(_Strict):
    worker: WorkerCfg = WorkerCfg()
    classes: dict[Name, ClassCfg]
    kinds: dict[Name, Name]

    @model_validator(mode="after")
    def _kinds_known(self) -> JobsCfg:
        bad = {k: c for k, c in self.kinds.items() if c not in self.classes}
        if bad:
            raise ValueError(f"kinds with an unknown class: {sorted(bad)}")
        if self.worker.reserved is not None and self.worker.reserved not in self.classes:
            raise ValueError("worker.reserved is not a class")
        return self


def _hhmm(v: str) -> time:
    try:
        h, m = v.split(":")
        return time(int(h), int(m))
    except ValueError as e:
        raise ValueError(f"bad time {v!r}: use HH:MM") from e


class Entry(_Strict):
    name: Name
    kind: Name
    days: Literal["trading", "weekdays", "daily"] | tuple[str, ...] = "trading"
    at: str | None = None
    every_min: Annotated[int, Field(ge=5, le=720)] | None = None
    between: tuple[str, str] | None = None
    payload: dict[str, Any] = Field(default_factory=dict)

    @field_validator("days")
    @classmethod
    def _days(cls, v: Any) -> Any:
        if isinstance(v, tuple) and (not v or any(d not in DAY_NAMES for d in v)):
            raise ValueError(f"days must be trading|weekdays|daily or names from {DAY_NAMES}")
        return v

    @model_validator(mode="after")
    def _when(self) -> Entry:
        if (self.at is None) == (self.every_min is None):
            raise ValueError(f"{self.name}: give either at or every_min")
        if self.at is not None:
            _hhmm(self.at)
        if self.every_min is not None:
            if self.between is None:
                raise ValueError(f"{self.name}: every_min needs between")
            a, b = (_hhmm(x) for x in self.between)
            if a >= b:
                raise ValueError(f"{self.name}: between must be increasing")
        return self

    def times(self) -> list[time]:
        if self.at is not None:
            return [_hhmm(self.at)]
        if self.between is None or self.every_min is None:
            raise ValueError(f"{self.name}: no times")
        a, b = (_hhmm(x) for x in self.between)
        out, m = [], a.hour * 60 + a.minute
        while m <= b.hour * 60 + b.minute:
            out.append(time(m // 60, m % 60))
            m += self.every_min
        return out


class ScheduleCfg(_Strict):
    job: list[Entry] = Field(default_factory=list)

    @model_validator(mode="after")
    def _unique(self) -> ScheduleCfg:
        names = [e.name for e in self.job]
        if len(names) != len(set(names)):
            raise ValueError("schedule entry names must be unique")
        return self


def _read(name: str, path: Path | None) -> dict[str, Any]:
    if path is not None:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    return tomllib.loads(
        resources.files("retcom_market.jobs").joinpath(f"defaults/{name}").read_text("utf-8")
    )


def load_jobs(path: Path | None = None) -> JobsCfg:
    return JobsCfg.model_validate(_read("jobs.toml", path))


def load_schedule(path: Path | None = None, jobs: JobsCfg | None = None) -> ScheduleCfg:
    cfg = ScheduleCfg.model_validate(_read("scheduler.toml", path))
    known = (jobs or load_jobs()).kinds
    bad = [e.name for e in cfg.job if e.kind not in known]
    if bad:
        raise ValueError(f"schedule entries with an unknown kind: {bad}")
    return cfg


@lru_cache
def default_jobs() -> JobsCfg:
    return load_jobs()

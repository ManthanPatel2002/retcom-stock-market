"""Load and validate the source / schedule / calendar configuration (TOML, strict schemas)."""

from __future__ import annotations

import tomllib
from datetime import datetime, time
from decimal import Decimal, InvalidOperation
from importlib import resources
from pathlib import Path
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from retcom_market.news.models import CalendarEventIn, Category, EventStatus, Impact, Region

_KEY = r"^[a-z0-9_]{2,64}$"
_HTTPS = r"^https://[^\s]{4,490}$"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class SourceConfig(_Strict):
    key: Annotated[str, Field(pattern=_KEY)]
    name: Annotated[str, Field(min_length=2, max_length=200)]
    kind: Literal["rss"]
    url: Annotated[str, Field(pattern=_HTTPS)]
    region: Region
    tier: Annotated[int, Field(ge=1, le=5)]
    interval_s: Annotated[int, Field(ge=60, le=86_400)]
    enabled: bool = True
    default_categories: tuple[Category, ...] = ()
    naive_tz: str = "UTC"
    note: str = ""

    @field_validator("naive_tz")
    @classmethod
    def _tz(cls, value: str) -> str:
        ZoneInfo(value)
        return value


class ScheduleConfig(_Strict):
    timezone: str = "Asia/Kolkata"
    active_start: time = time(8, 0)
    active_end: time = time(17, 0)
    off_hours_interval_s: Annotated[int, Field(ge=60, le=86_400)] = 1800
    max_backoff_s: Annotated[int, Field(ge=60, le=86_400)] = 1800
    circuit_after_failures: Annotated[int, Field(ge=1, le=100)] = 5
    jitter: Annotated[float, Field(ge=0, le=0.5)] = 0.1
    job_timeout_s: Annotated[int, Field(ge=5, le=600)] = 60

    @field_validator("timezone")
    @classmethod
    def _tz(cls, value: str) -> str:
        ZoneInfo(value)
        return value

    @model_validator(mode="after")
    def _window(self) -> ScheduleConfig:
        if self.active_start >= self.active_end:
            raise ValueError("active_start must be before active_end")
        return self


class HttpConfig(_Strict):
    user_agent: Annotated[str, Field(min_length=3, max_length=100)] = "retcom-newsbot/0.1"
    timeout_s: Annotated[float, Field(gt=0, le=60)] = 10.0
    max_bytes: Annotated[int, Field(ge=10_000, le=20_000_000)] = 2_000_000
    min_host_spacing_s: Annotated[float, Field(ge=0, le=60)] = 2.0


class RetentionConfig(_Strict):
    raw_days: Annotated[int, Field(ge=1, le=3650)] = 30
    fetch_runs_days: Annotated[int, Field(ge=1, le=3650)] = 14


class CalendarConfig(_Strict):
    bls_ics_url: Annotated[str, Field(pattern=_HTTPS)]
    bls_ics_interval_s: Annotated[int, Field(ge=3600, le=604_800)] = 86_400
    bls_api_url: Annotated[str, Field(pattern=_HTTPS)]
    bls_actuals_interval_s: Annotated[int, Field(ge=60, le=3600)] = 120
    actuals_lookback_hours: Annotated[int, Field(ge=1, le=240)] = 72


class NewsConfig(_Strict):
    http: HttpConfig = HttpConfig()
    schedule: ScheduleConfig = ScheduleConfig()
    retention: RetentionConfig = RetentionConfig()
    calendar: CalendarConfig
    sources: tuple[SourceConfig, ...]

    @model_validator(mode="after")
    def _unique_keys(self) -> NewsConfig:
        keys = [s.key for s in self.sources]
        if len(keys) != len(set(keys)):
            raise ValueError("duplicate source key")
        return self

    @property
    def enabled_sources(self) -> tuple[SourceConfig, ...]:
        return tuple(s for s in self.sources if s.enabled)


class ManualEvent(_Strict):
    event_key: Annotated[str, Field(pattern=r"^[A-Z0-9_]{2,40}$")]
    title: Annotated[str, Field(min_length=2, max_length=300)]
    country: Literal["IN", "US", "GLOBAL"]
    category: Category
    impact: Impact
    scheduled_at: datetime
    status: EventStatus = EventStatus.SCHEDULED
    source_url: Annotated[str, Field(pattern=_HTTPS)]
    period: Annotated[str, Field(max_length=16)] | None = None
    unit: Annotated[str, Field(max_length=16)] | None = None
    actual: str | None = None
    previous: str | None = None
    consensus: str | None = None
    note: Annotated[str, Field(max_length=300)] | None = None

    @field_validator("scheduled_at")
    @classmethod
    def _aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("scheduled_at needs a UTC offset")
        return value

    @field_validator("actual", "previous", "consensus")
    @classmethod
    def _decimal(cls, value: str | None) -> str | None:
        if value is not None:
            try:
                Decimal(value)
            except InvalidOperation as exc:
                raise ValueError("not a decimal string") from exc
        return value

    def to_event(self) -> CalendarEventIn:
        def dec(v: str | None) -> Decimal | None:
            return Decimal(v) if v is not None else None

        return CalendarEventIn(
            event_key=self.event_key,
            title=self.title,
            country=self.country,
            category=self.category,
            impact=self.impact,
            scheduled_at=self.scheduled_at,
            status=self.status,
            source="manual",
            source_url=self.source_url,
            period=self.period,
            unit=self.unit,
            consensus=dec(self.consensus),
            actual=dec(self.actual),
            previous=dec(self.previous),
            note=self.note,
        )


class ManualCalendar(_Strict):
    events: tuple[ManualEvent, ...]


def _read_toml(path: Path | None, default_name: str) -> dict[str, object]:
    if path is not None:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    text = (
        resources.files("retcom_market.news").joinpath("defaults", default_name).read_text("utf-8")
    )
    return tomllib.loads(text)


def load_config(path: Path | None = None) -> NewsConfig:
    return NewsConfig.model_validate(_read_toml(path, "sources.toml"))


def load_manual_calendar(path: Path | None = None) -> tuple[CalendarEventIn, ...]:
    cal = ManualCalendar.model_validate(_read_toml(path, "calendar.toml"))
    return tuple(e.to_event() for e in cal.events)

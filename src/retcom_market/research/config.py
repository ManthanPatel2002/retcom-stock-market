"""``research.toml`` and the ``RESEARCH_TRIGGER_MODE`` switch."""

from __future__ import annotations

import tomllib
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Final, Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULTS = Path(__file__).resolve().parent / "defaults" / "research.toml"
TriggerMode = Literal["manual", "scheduled"]
MANUAL_SKIP: Final = "manual mode: research starts only from Start Researching (use --force)"


class ResearchCfg(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    max_sessions_per_day: Annotated[int, Field(ge=1, le=100)]
    retry_hours: Annotated[int, Field(ge=1, le=72)]
    max_backtests: Annotated[int, Field(ge=0, le=10)]
    max_ideas_per_agent: Annotated[int, Field(ge=0, le=5)]
    max_versions_per_strategy: Annotated[int, Field(ge=1, le=500)]
    backtest_timeframes: tuple[Literal["1d", "1m"], ...]
    backtest_wait_h: Annotated[int, Field(ge=1, le=48)]
    refresh_below_pct: Annotated[int, Field(ge=1, le=100)]
    refresh_timeout_min: Annotated[int, Field(ge=1, le=240)]
    shortlist: Annotated[int, Field(ge=1, le=30)]
    news_items: Annotated[int, Field(ge=1, le=100)]
    max_evidence_chars: Annotated[int, Field(ge=2000, le=200_000)]
    min_bars_current_pct: Annotated[int, Field(ge=0, le=100)]


def load(path: Path | None = None) -> ResearchCfg:
    with (path or DEFAULTS).open("rb") as f:
        return ResearchCfg.model_validate(tomllib.load(f))


@lru_cache
def default_cfg() -> ResearchCfg:
    return load()


class ResearchSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    research_trigger_mode: TriggerMode = "manual"


def trigger_mode() -> TriggerMode:
    """``manual``: timers never start full research. ``scheduled``: the old timers may."""
    return ResearchSettings().research_trigger_mode

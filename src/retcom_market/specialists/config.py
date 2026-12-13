"""Specialist settings from ``defaults/specialists.toml`` (validated, unknown keys rejected)."""

from __future__ import annotations

import tomllib
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

DEFAULTS = Path(__file__).resolve().parent / "defaults" / "specialists.toml"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class FreshnessCfg(_Strict):
    daily_bars_max_sessions_behind: int = Field(ge=0, le=5)
    daily_bars_fallback_max_days: int = Field(ge=1, le=10)
    fundamentals_max_age_days: int = Field(ge=30, le=800)
    chain_max_age_min: int = Field(ge=1, le=60)
    news_window_hours: int = Field(ge=1, le=720)


class TechnicalCfg(_Strict):
    min_bars: int = Field(ge=30)
    swing_k: int = Field(ge=2, le=5)
    swing_lookback: int = Field(ge=20, le=500)
    atr_period: int = Field(ge=5, le=50)
    atr_stop_mult_swing: Decimal = Field(gt=0, le=5)
    atr_stop_mult_long_term: Decimal = Field(gt=0, le=10)
    structure_buffer_atr: Decimal = Field(ge=0, le=1)
    tick: Decimal = Field(gt=0)
    rsi_bull_band: tuple[Decimal, Decimal]


class FundTechCfg(_Strict):
    fund_min: Decimal = Field(ge=0, le=100)


class SpecialistsCfg(_Strict):
    freshness: FreshnessCfg
    technical: TechnicalCfg
    fundtech: FundTechCfg


def load(path: Path = DEFAULTS) -> SpecialistsCfg:
    with path.open("rb") as f:
        return SpecialistsCfg.model_validate(tomllib.load(f))


@lru_cache
def get() -> SpecialistsCfg:
    return load()

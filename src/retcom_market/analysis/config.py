"""Analysis settings from ``defaults/analysis.toml`` (validated, cached)."""

from __future__ import annotations

import tomllib
from decimal import Decimal
from functools import lru_cache
from importlib import resources

from pydantic import BaseModel, ConfigDict, Field


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class EntryCfg(_Strict):
    target_r: dict[str, tuple[Decimal, ...]]
    pullback_atr: Decimal = Field(gt=0, le=3)
    min_stop_gap_atr: Decimal = Field(ge=0, le=3)


class ScreenCfg(_Strict):
    min_market_cap_cr: Decimal = Field(ge=0)
    min_adv_inr: Decimal = Field(ge=0)
    min_years: int = Field(ge=2, le=10)
    roce_median_min: Decimal
    debt_equity_max: Decimal = Field(ge=0)
    interest_cover_min: Decimal = Field(ge=0)
    revenue_cagr_min: Decimal
    pat_cagr_min: Decimal
    cfo_pat_sum_min: Decimal
    peg_max: Decimal = Field(gt=0)
    quality_weight: Decimal = Field(ge=0, le=1)
    valuation_weight: Decimal = Field(ge=0, le=1)
    min_coverage: Decimal = Field(ge=0, le=1)
    top_n: int = Field(ge=1, le=50)


class AnalysisCfg(_Strict):
    entry: EntryCfg
    screen: ScreenCfg


@lru_cache(maxsize=1)
def get() -> AnalysisCfg:
    raw = resources.files("retcom_market.analysis").joinpath("defaults/analysis.toml")
    return AnalysisCfg.model_validate(tomllib.loads(raw.read_text(encoding="utf-8")))

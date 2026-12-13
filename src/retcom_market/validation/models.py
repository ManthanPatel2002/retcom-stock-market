"""Validation input and output (validation-result.v1). Strict, extra fields rejected."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from retcom_market.specialists.contract import SpecialistResult

Verdict = Literal[
    "ok",
    "conditional",
    "no_suitable_setup",
    "conflicting_evidence",
    "insufficient_data",
    "rejected",
]
# Higher = worse. The final verdict is the worst failed check: a warning can never upgrade it.
RANK: dict[str, int] = {
    "ok": 0,
    "conditional": 1,
    "no_suitable_setup": 2,
    "conflicting_evidence": 3,
    "insufficient_data": 4,
    "rejected": 5,
}
Horizon = Literal["intraday", "swing", "long_term"]
Px = Annotated[Decimal, Field(gt=0, lt=10_000_000)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class TradePlan(_Strict):
    """A trade idea to check. Levels come from code (specialists/workflows), never from the LLM."""

    symbol: Annotated[str, Field(min_length=1, max_length=40)]
    horizon: Horizon
    side: Literal["long", "short"]
    entry: Px
    stop: Px
    targets: Annotated[tuple[Px, ...], Field(min_length=1, max_length=5)]
    target_weights: tuple[Decimal, ...] = ()  # % exited at each target; empty = first target only
    style: str | None = None  # regime style key (advisor.regime.STYLES)
    instrument_kind: Literal["equity", "option", "future"] = "equity"
    strategy_id: str | None = None
    strategy_version: int | None = None
    invalidation: Annotated[str, Field(max_length=300)] = ""
    snapshot_ids: tuple[str, ...] = ()

    @model_validator(mode="after")
    def _weights(self) -> TradePlan:
        if self.target_weights:
            if len(self.target_weights) != len(self.targets):
                raise ValueError("one weight per target")
            if sum(self.target_weights) != 100 or any(w <= 0 for w in self.target_weights):
                raise ValueError("target weights must be positive and sum to 100")
        return self


class QuoteIn(_Strict):
    price: Px
    live: bool
    ts: AwareDatetime
    snapshot_id: str


class LastBar(_Strict):
    close: Px
    session: date
    snapshot_id: str


class SizeIn(_Strict):
    quantity: Annotated[int, Field(ge=0)]
    risk_inr: Annotated[Decimal, Field(ge=0)]
    budget_inr: Annotated[Decimal, Field(ge=0)]
    position_value_inr: Annotated[Decimal, Field(ge=0)]


class EventIn(_Strict):
    at: AwareDatetime
    impact: Literal["high", "medium", "low"]
    title: Annotated[str, Field(max_length=300)]


class EligibilityIn(_Strict):
    allowed: bool
    status: str
    validation: Literal["validated", "unvalidated", "not_trading"]
    reason: str = ""


class Preferences(_Strict):
    """Only what the user stated (never inferred)."""

    risk_tolerance: Literal["low", "medium", "high"] | None = None
    horizons: tuple[Horizon, ...] = ()
    fno_allowed: bool | None = None
    max_position_pct: Annotated[Decimal, Field(gt=0, le=100)] | None = None


class ValidationInput(_Strict):
    now: AwareDatetime
    horizon: Horizon
    plan: TradePlan | None = None
    specialists: tuple[SpecialistResult, ...] = ()
    quote: QuoteIn | None = None
    last_bar: LastBar | None = None
    atr: Annotated[Decimal, Field(gt=0)] | None = None
    adv_inr: Annotated[Decimal, Field(ge=0)] | None = None
    size: SizeIn | None = None
    capital_inr: Annotated[Decimal, Field(gt=0)] | None = None
    regime: dict[str, object] | None = None  # stored regime payload (has allowed_styles)
    regime_as_of: AwareDatetime | None = None
    eligibility: EligibilityIn | None = None
    events: tuple[EventIn, ...] = ()
    news_feed_ok: bool | None = None
    preferences: Preferences = Preferences()


class Check(_Strict):
    id: str
    passed: bool
    effect: Verdict  # the verdict this check forces when it fails ("ok" for info only)
    reason: str = ""


class Contradiction(_Strict):
    a: str
    b: str
    detail: str


class ValidationResult(_Strict):
    schema_version: Literal["validation-result.v1"] = "validation-result.v1"
    verdict: Verdict
    checks: tuple[Check, ...]
    reasons: tuple[str, ...]
    contradictions: tuple[Contradiction, ...] = ()
    show_trade_plan: bool  # entry/stop/target card (ok or conditional only)
    show_levels: bool  # informational support/resistance (not for rejected/insufficient)
    r_multiples: tuple[Decimal, ...] = ()
    reward_risk: Decimal | None = None
    as_of: datetime

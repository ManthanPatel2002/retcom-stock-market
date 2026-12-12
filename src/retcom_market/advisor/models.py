"""Validated records exchanged between the agents and the engine.

Strict: unknown fields are rejected.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from retcom_market.advisor.costs import Segment

Price = Annotated[Decimal, Field(gt=0, le=Decimal("10000000"), max_digits=14, decimal_places=4)]
Pct = Annotated[Decimal, Field(ge=0, le=100)]
Symbol = Annotated[str, Field(pattern=r"^[A-Z0-9&_\-:]{1,40}$")]
ShortText = Annotated[str, Field(min_length=1, max_length=400)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Timeframe(StrEnum):
    INTRADAY = "intraday"
    SWING = "swing"
    LONG_TERM = "long_term"
    WEEKLY_EXPIRY = "weekly_expiry"


class Side(StrEnum):
    BUY = "buy"
    SELL = "sell"


class Bias(StrEnum):
    BULL = "bull"
    BEAR = "bear"
    NEUTRAL = "neutral"


class Instrument(_Strict):
    exchange: Literal["NSE", "BSE", "MCX"]
    symbol: Symbol
    segment: Segment
    expiry: date | None = None
    strike: Price | None = None
    option_type: Literal["CE", "PE"] | None = None
    lot_size: Annotated[int, Field(ge=1, le=100_000)] = 1
    sector: Annotated[str, Field(max_length=60)] = "unknown"
    small_cap: bool = False

    @model_validator(mode="after")
    def _derivative_fields(self) -> Instrument:
        if self.segment is Segment.OPTIONS and (
            self.expiry is None or self.strike is None or self.option_type is None
        ):
            raise ValueError("options need expiry, strike and option_type")
        if self.segment is Segment.FUTURES and self.expiry is None:
            raise ValueError("futures need expiry")
        return self


def instrument_id(i: Instrument) -> str:
    """Stable identity of an instrument across runs and repos: EXCHANGE:SEGMENT:SYMBOL, plus
    :EXPIRY for derivatives and :STRIKE+TYPE for options, e.g. NSE:options:NIFTY:2026-12-17:25700CE.
    Built only from the listed contract terms, never from a broker token."""
    parts = [i.exchange, i.segment.value, i.symbol]
    if i.expiry is not None:
        parts.append(i.expiry.isoformat())
    if i.strike is not None or i.option_type is not None:
        strike = "" if i.strike is None else format(i.strike.normalize(), "f")
        parts.append(f"{strike}{i.option_type or ''}")
    return ":".join(parts)


class Target(_Strict):
    price: Price
    pct_qty: Annotated[int, Field(gt=0, le=100)]


class Leg(_Strict):
    """One leg of a defined-risk option structure (spread / iron fly). ``ratio`` in lots."""

    side: Side
    option_type: Literal["CE", "PE"]
    strike: Price
    ratio: Annotated[int, Field(ge=1, le=4)] = 1
    premium: Price | None = None  # mid at decision time (information only)


class Candidate(_Strict):
    """A setup produced by a scanner. Prices only; the risk engine decides quantity."""

    strategy_id: Annotated[str, Field(pattern=r"^[a-z0-9_]{2,40}$")]
    strategy_version: Annotated[int, Field(ge=1)] = 1
    timeframe: Timeframe
    instrument: Instrument
    side: Side
    entry_type: Literal["limit", "stop", "market_on_trigger"]
    entry: Price
    stop_loss: Price
    targets: Annotated[tuple[Target, ...], Field(min_length=1, max_length=4)]
    valid_until: AwareDatetime
    atr: Price
    impact_cost_pct: Annotated[Decimal, Field(ge=0, le=100)] = Decimal("0.05")
    max_loss_per_unit: Price | None = (
        None  # defined-risk option structures (net debit or width-credit)
    )
    holding_days_max: Annotated[int, Field(ge=0, le=3650)]
    # Multi-leg option structures: ``instrument`` is the first bought leg; all legs are listed
    # here (same expiry). Sold quantity per type never exceeds bought quantity (no naked shorts).
    legs: Annotated[tuple[Leg, ...], Field(max_length=4)] = ()
    snapshot_ids: Annotated[tuple[str, ...], Field(min_length=1)]
    as_of: AwareDatetime

    @model_validator(mode="after")
    def _levels(self) -> Candidate:
        if sum(t.pct_qty for t in self.targets) != 100:
            raise ValueError("target quantities must sum to 100%")
        long = self.side is Side.BUY
        if long and not self.stop_loss < self.entry:
            raise ValueError("long stop must be below entry")
        if not long and not self.stop_loss > self.entry:
            raise ValueError("short stop must be above entry")
        for t in self.targets:
            if (long and t.price <= self.entry) or (not long and t.price >= self.entry):
                raise ValueError("targets must be beyond entry in the trade direction")
        if self.instrument.segment is Segment.OPTIONS and self.max_loss_per_unit is None:
            raise ValueError("options must be defined-risk: max_loss_per_unit required")
        if self.legs:
            if self.instrument.segment is not Segment.OPTIONS:
                raise ValueError("legs are only for option structures")
            for kind in ("CE", "PE"):
                sold = sum(
                    x.ratio for x in self.legs if x.option_type == kind and x.side is Side.SELL
                )
                bought = sum(
                    x.ratio for x in self.legs if x.option_type == kind and x.side is Side.BUY
                )
                if sold > bought:
                    raise ValueError("naked short option legs are not allowed")
        return self

    @property
    def risk_per_unit(self) -> Decimal:
        dist = abs(self.entry - self.stop_loss)
        return min(dist, self.max_loss_per_unit) if self.max_loss_per_unit else dist

    @property
    def reward_risk(self) -> Decimal:
        """Quantity-weighted reward to the targets / risk to the stop."""
        reward = sum(
            (abs(t.price - self.entry) * t.pct_qty / 100 for t in self.targets), Decimal(0)
        )
        return reward / self.risk_per_unit


class Reasons(_Strict):
    technical: tuple[ShortText, ...] = ()
    fundamental: tuple[ShortText, ...] = ()
    news: tuple[ShortText, ...] = ()
    flows: tuple[ShortText, ...] = ()

    @model_validator(mode="after")
    def _some(self) -> Reasons:
        if not (self.technical or self.fundamental or self.news or self.flows):
            raise ValueError("at least one reason is required")
        if max(len(self.technical), len(self.fundamental), len(self.news), len(self.flows)) > 3:
            raise ValueError("at most 3 bullets per reason group")
        return self


class Invalidation(_Strict):
    text: ShortText
    rule: Annotated[
        str,
        Field(pattern=r"^(CLOSE_BELOW|CLOSE_ABOVE|PRICE_BELOW|PRICE_ABOVE|NEWS|TIME)\(.{1,60}\)$"),
    ]


class AgentVote(_Strict):
    agent: Annotated[str, Field(pattern=r"^[a-z\-]{3,40}$")]
    bias: Bias
    strength: Annotated[Decimal, Field(ge=0, le=1)]


class RecommendationIn(_Strict):
    """What the orchestrator submits. Quantity, risk and confidence are computed, never supplied."""

    run_id: Annotated[str, Field(min_length=8, max_length=64)]
    candidate: Candidate
    reasons: Reasons
    knowledge_used: Annotated[
        tuple[Annotated[str, Field(pattern=r"^knowledge/[\w\-/]+\.md(#[\w\-]+)?$")], ...],
        Field(min_length=1),
    ]
    invalidation: Invalidation
    votes: Annotated[tuple[AgentVote, ...], Field(min_length=1)]
    regime: dict[str, str]
    events_in_window: tuple[ShortText, ...] = ()
    news_check: ShortText


class DataFreshness(_Strict):
    age_min: Annotated[Decimal, Field(ge=0)] | None = None
    ok: bool


class AgentView(_Strict):
    instrument: Annotated[str, Field(min_length=1, max_length=60)]
    bias: Bias
    strength: Annotated[Decimal, Field(ge=0, le=1)]
    horizon: Timeframe
    evidence: tuple[ShortText, ...] = ()
    snapshot_ids: tuple[str, ...] = ()


class CandidateReview(_Strict):
    """A trader's review of one of its own candidates (``advisor agents scan`` row id)."""

    candidate_id: Annotated[str, Field(pattern=r"^[0-9a-f\-]{36}$")]
    keep: bool
    bias: Bias
    strength: Annotated[Decimal, Field(ge=0, le=1)]
    evidence: Annotated[tuple[ShortText, ...], Field(max_length=8)] = ()
    drop_reason: Annotated[str, Field(max_length=300)] = ""


class AgentReport(_Strict):
    agent: Annotated[str, Field(pattern=r"^[a-z\-]{3,40}$")]
    run_id: Annotated[str, Field(min_length=8, max_length=64)]
    as_of: AwareDatetime
    data_freshness: dict[str, DataFreshness] = {}
    views: tuple[AgentView, ...] = ()
    candidates: Annotated[tuple[CandidateReview, ...], Field(max_length=100)] = ()
    risks: tuple[ShortText, ...] = ()
    knowledge_used: Annotated[tuple[str, ...], Field(min_length=1)]
    missing_data: tuple[str, ...] = ()
    notes: Annotated[str, Field(max_length=4000)] = ""

    @model_validator(mode="after")
    def _views_need_snapshots(self) -> AgentReport:
        for v in self.views:
            if v.bias is not Bias.NEUTRAL and not v.snapshot_ids:
                raise ValueError(
                    f"view on {v.instrument} has no snapshot_ids (numbers must come from data)"
                )
        return self


def utc_now() -> datetime:
    from datetime import UTC

    return datetime.now(UTC)

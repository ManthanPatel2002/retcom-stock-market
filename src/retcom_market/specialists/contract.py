"""``specialist-result.v1``: the one output shape of every specialist
(docs/advisor-chat/ARCHITECTURE.md).

Rules the model enforces (a result that breaks one is invalid and never reaches the advisor):
- Every fact names its source (a data ``snapshot_id`` or an evidence id such as ``kb:...``,
  ``news:...``).
- Every level comes from a calculation in the same result (``basis`` = a calculation id).
  Specialists never invent levels.
- A non-neutral view needs snapshot ids, and each one must be a fact source or an evidence ref.
- ``failed``/``timeout``/``cancelled``/``not_applicable`` results carry no analysis, so a failure
  can never look like a finding. ``insufficient_data`` and ``partial`` must say what is missing.
- ``ranking_score`` orders candidates. It is NOT a probability of profit."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from retcom_market.advisor.models import AgentView, Bias, DataFreshness, ShortText

SCHEMA_VERSION: Literal["specialist-result.v1"] = "specialist-result.v1"
SpecialistId = Literal[
    "fundamental-trader", "technical-trader", "news-trader", "fundtech-trader", "option-trader"
]
SPECIALIST_IDS: tuple[SpecialistId, ...] = (
    "fundamental-trader",
    "technical-trader",
    "news-trader",
    "fundtech-trader",
    "option-trader",
)
Status = Literal[
    "ok", "partial", "insufficient_data", "failed", "timeout", "cancelled", "not_applicable"
]
EMPTY_STATUSES = frozenset({"failed", "timeout", "cancelled", "not_applicable"})
ErrorCode = Literal[
    "timeout", "cancelled", "internal_error", "invalid_input", "invalid_output", "not_applicable"
]
Key = Annotated[str, Field(pattern=r"^[a-z0-9_.:\-]{1,80}$")]
Ref = Annotated[str, Field(min_length=1, max_length=300)]
Value = Decimal | str | bool | None
LevelKind = Literal[
    "support", "resistance", "stop", "target", "entry_low", "entry_high", "invalidation"
]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Fact(_Strict):
    key: Key
    label: Annotated[str, Field(min_length=1, max_length=120)]
    value: Value
    unit: Annotated[str, Field(max_length=20)] = ""
    source: Ref  # snapshot id or evidence id
    as_of: AwareDatetime | None = None


class Calculation(_Strict):
    id: Key
    formula: Annotated[str, Field(min_length=1, max_length=200)]
    inputs: dict[str, str] = {}  # name -> decimal string or a fact key
    value: Decimal | None = None
    unit: Annotated[str, Field(max_length=20)] = ""


class Level(_Strict):
    kind: LevelKind
    price: Annotated[Decimal, Field(gt=0)]
    basis: Key  # id of a Calculation in the same result
    note: Annotated[str, Field(max_length=200)] = ""


class Hypothesis(_Strict):
    text: ShortText
    supports: tuple[Key, ...] = ()  # fact keys
    confirm_if: Annotated[str, Field(max_length=300)] = ""
    invalidate_if: Annotated[str, Field(max_length=300)] = ""


class SpecialistResult(_Strict):
    schema_version: Literal["specialist-result.v1"] = SCHEMA_VERSION
    agent: SpecialistId
    status: Status
    instrument: Annotated[str, Field(min_length=1, max_length=60)]
    started_at: AwareDatetime
    finished_at: AwareDatetime
    data_freshness: dict[str, DataFreshness] = {}
    facts: Annotated[tuple[Fact, ...], Field(max_length=80)] = ()
    calculations: Annotated[tuple[Calculation, ...], Field(max_length=60)] = ()
    view: AgentView | None = None
    hypotheses: Annotated[tuple[Hypothesis, ...], Field(max_length=10)] = ()
    levels: Annotated[tuple[Level, ...], Field(max_length=20)] = ()
    risks: Annotated[tuple[ShortText, ...], Field(max_length=20)] = ()
    missing_data: Annotated[tuple[ShortText, ...], Field(max_length=20)] = ()
    limitations: Annotated[tuple[ShortText, ...], Field(max_length=10)] = ()
    evidence_refs: Annotated[tuple[Ref, ...], Field(max_length=40)] = ()
    knowledge_used: Annotated[tuple[Ref, ...], Field(max_length=20)] = ()
    ranking_score: Annotated[Decimal, Field(ge=0, le=1)] | None = None
    error_code: ErrorCode | None = None

    @model_validator(mode="after")
    def _rules(self) -> SpecialistResult:
        if self.finished_at < self.started_at:
            raise ValueError("finished_at before started_at")
        analysis = (self.facts, self.calculations, self.levels, self.hypotheses)
        if self.status in EMPTY_STATUSES:
            if any(analysis) or self.view is not None or self.ranking_score is not None:
                raise ValueError(f"a {self.status} result carries no analysis")
            if self.status in ("failed", "timeout", "cancelled") and self.error_code is None:
                raise ValueError(f"a {self.status} result needs an error_code")
        elif self.error_code is not None:
            raise ValueError("error_code is only for failed/timeout/cancelled/not_applicable")
        if self.status in ("insufficient_data", "partial") and not self.missing_data:
            raise ValueError(f"a {self.status} result must list missing_data")
        directional = self.view is not None and self.view.bias is not Bias.NEUTRAL
        if self.status == "insufficient_data" and (self.levels or directional):
            raise ValueError("insufficient_data allows no levels and no directional view")
        calc_ids = {c.id for c in self.calculations}
        if len(calc_ids) != len(self.calculations):
            raise ValueError("duplicate calculation ids")
        for lv in self.levels:
            if lv.basis not in calc_ids:
                raise ValueError(
                    f"level {lv.kind} {lv.price}: basis {lv.basis} is not a calculation"
                )
        if self.view is not None and self.view.bias is not Bias.NEUTRAL:
            known = {f.source for f in self.facts} | set(self.evidence_refs)
            if not self.view.snapshot_ids or not set(self.view.snapshot_ids) <= known:
                raise ValueError("a directional view needs snapshot_ids that back its facts")
        return self


def empty(
    agent: SpecialistId,
    instrument: str,
    status: Status,
    started_at: datetime,
    finished_at: datetime,
    *,
    error_code: ErrorCode | None = None,
    missing: tuple[str, ...] = (),
    limitations: tuple[str, ...] = (),
) -> SpecialistResult:
    """A result with no analysis: failures, timeouts, not-applicable, or no data at all."""
    return SpecialistResult(
        agent=agent,
        status=status,
        instrument=instrument,
        started_at=started_at,
        finished_at=finished_at,
        missing_data=missing,
        limitations=limitations,
        error_code=error_code,
    )

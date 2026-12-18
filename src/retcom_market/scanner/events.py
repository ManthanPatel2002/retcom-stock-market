"""Contract ``opportunity-event.v1``: one opportunity state change, published best-effort on Redis
``ui:opps`` after the scan commits (the DB stays the source of truth; the UI also polls).

This module is the one schema authority: the backend validates with ``OpportunityEventV1`` and the
frontend mirrors it in zod, both against the golden fixture
``tests/contracts/opportunity_event.v1.json``. No prices beyond the setup levels, no user data."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
)

from retcom_market.scanner.states import State

log = logging.getLogger("retcom.scanner.events")

OPPS = "ui:opps"
SCHEMA: Literal["opportunity-event.v1"] = "opportunity-event.v1"
Ident = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_.:&-]{1,64}$")]
Num = Annotated[str, StringConstraints(pattern=r"^\d+(\.\d+)?$")]


class OpportunityEventV1(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["opportunity-event.v1"] = SCHEMA
    at: AwareDatetime
    opportunity_id: Annotated[str, StringConstraints(pattern=r"^[0-9a-f-]{36}$")]
    strategy_id: Annotated[str, StringConstraints(pattern=r"^[a-z0-9_]{2,40}$")]
    strategy_version: Annotated[int, Field(ge=1)]
    symbol: Ident
    side: Literal["buy", "sell"]
    from_state: State | None = None
    to_state: State
    reason: Annotated[str, StringConstraints(max_length=200)] = ""
    entry: Num | None = None
    stop: Num | None = None


def build(payload: dict[str, Any], at: datetime | None = None) -> dict[str, Any]:
    """Validated JSON body (raises ``ValidationError``)."""
    ev = OpportunityEventV1.model_validate({"at": at or datetime.now(UTC), **payload})
    return ev.model_dump(mode="json", exclude_none=True)


def publish(events: list[dict[str, Any]]) -> int:
    """Publish already-built events; returns how many were sent (0 without Redis)."""
    if not events:
        return 0
    from retcom_market.advisor.notify import _client

    c = _client()
    if c is None:
        return 0
    n = 0
    for body in events:
        try:
            c.publish(OPPS, json.dumps(body, separators=(",", ":")))
            n += 1
        except Exception as e:  # best effort: the scan already committed
            log.warning("opportunity event not published: %s", type(e).__name__)
            break
    return n


def safe_build(payload: dict[str, Any], at: datetime) -> dict[str, Any] | None:
    try:
        return build(payload, at)
    except ValidationError as e:
        log.error("opportunity event refused by the contract: %d errors", e.error_count())
        return None

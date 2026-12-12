"""Contract ``paper-event.v1``: the paper engine's account events on the wire (Milestone D).

One authority: the backend paper service serialises every ``sim.engine.Event`` with
``to_wire`` before publishing it on ``paper:ev:<account>``; the WebSocket relays it to the web
app (frontend ``EngineEvent``, fixture ``tests/contracts/paper_event.v1.json``). Paper only:
these events describe simulated orders and fills, never broker orders.

Compatibility (docs/CONTRACTS.md §4): additive keys inside ``data`` are allowed (each kind has a
minimum set); unknown top-level keys, a missing core key or an unknown ``kind`` break the
contract and need ``paper-event.v2``. Persisted rows (``paper.order_events``) are not this wire
form and are not changed by it.
"""

from __future__ import annotations

import json
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, JsonValue, model_validator

from retcom_market.sim.engine import Event

PAPER_EVENT_SCHEMA: Literal["paper-event.v1"] = "paper-event.v1"
Kind = Literal["order", "fill", "ledger", "position", "gtt", "alert", "settlement"]
# Minimum ``data`` keys per kind (what the engine emits today). "position" and "settlement" are
# declared for the stream but not emitted yet: they only need to be objects.
REQUIRED: dict[str, frozenset[str]] = {
    "order": frozenset({"id", "token", "side", "qty", "filled", "status", "type", "product"}),
    "fill": frozenset({"id", "order", "token", "side", "qty", "price", "charges"}),
    "ledger": frozenset(),
    "position": frozenset(),
    "gtt": frozenset({"id", "status"}),
    "alert": frozenset({"type"}),
    "settlement": frozenset(),
}


class PaperEventV1(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["paper-event.v1"] = PAPER_EVENT_SCHEMA
    kind: Kind
    ts: AwareDatetime
    account_id: str = Field(min_length=1, max_length=64)
    data: dict[str, JsonValue]

    @model_validator(mode="after")
    def _kind_keys(self) -> PaperEventV1:
        missing = REQUIRED[self.kind] - set(self.data)
        if missing:
            raise ValueError(f"{self.kind} event lacks {sorted(missing)}")
        if self.kind == "ledger" and not (
            {"cash"} <= set(self.data) or {"kind", "amount"} <= set(self.data)
        ):
            raise ValueError("ledger event needs cash, or kind and amount")
        return self


def validate(ev: Event) -> PaperEventV1:
    """Raises ``pydantic.ValidationError`` when ``ev`` breaks the contract."""
    return PaperEventV1.model_validate(
        {"kind": ev.kind, "ts": ev.ts, "account_id": ev.account_id, "data": ev.data}
    )


def to_wire(ev: Event) -> str:
    """The published JSON text of ``ev`` (compact; ``ts`` ISO-8601 with its offset)."""
    m = validate(ev)
    body = {
        "schema_version": m.schema_version,
        "kind": m.kind,
        "ts": ev.ts.isoformat(),
        "account_id": m.account_id,
        "data": m.data,
    }
    return json.dumps(body, separators=(",", ":"))

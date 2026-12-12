"""Best-effort live events for the web UI: publish small JSON messages on Redis pub/sub.

Channels match the backend (``retcom.system.events``): ``ui:agent`` (runs, activity) and
``ui:recs`` (recommendation created/changed). Without REDIS_URL, or if Redis is down, this is a
no-op: the database stays the source of truth and the UI also polls it.

Contract ``ui-event.v1`` (workspace docs/CONTRACTS.md §5): ``UiEventV1`` is the one definition of
these payloads. Every event is validated before it is sent (a bad one is logged and dropped),
and a golden fixture is mirrored in the frontend. The backend relays ``data`` unchanged."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from functools import lru_cache
from typing import Annotated, Any, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, StringConstraints, ValidationError

from retcom_market.advisor.settings import get_settings

log = logging.getLogger("retcom.advisor.notify")
AGENT = "ui:agent"
RECS = "ui:recs"


UI_EVENT_SCHEMA: Literal["ui-event.v1"] = "ui-event.v1"
Short = Annotated[str, StringConstraints(max_length=200)]
Ident = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_.:&-]{1,64}$")]


class UiEventV1(BaseModel):
    """One live UI event. ``type`` says which optional ids are set; ``text`` is display text."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["ui-event.v1"] = UI_EVENT_SCHEMA
    at: AwareDatetime
    type: Literal["run", "veto", "rec"]
    kind: Annotated[str, StringConstraints(pattern=r"^[a-z_]{1,40}$")]
    text: Short | None = None
    run_id: Ident | None = None
    symbol: Ident | None = None
    rec_id: Ident | None = None
    side: Literal["BUY", "SELL"] | None = None
    confidence: Annotated[str, StringConstraints(pattern=r"^\d+(\.\d+)?$")] | None = None


def event(payload: dict[str, Any], at: datetime | None = None) -> dict[str, Any]:
    """The validated JSON body of one event (raises ``pydantic.ValidationError`` if invalid).
    Display text is cut to 200 characters rather than refused."""
    text = payload.get("text")
    if isinstance(text, str):
        payload = {**payload, "text": text[:200]}
    ev = UiEventV1.model_validate({"at": at or datetime.now(UTC), **payload})
    return ev.model_dump(mode="json", exclude_none=True)


@lru_cache
def _client() -> Any | None:
    url = get_settings().redis_url
    if url is None:
        return None
    import redis  # local import: optional at runtime

    return redis.Redis.from_url(url.get_secret_value(), socket_timeout=1, socket_connect_timeout=1)


def publish(channel: str, payload: dict[str, Any]) -> bool:
    """Publish ``payload`` (plus ``at``) on ``channel``. Returns False when skipped or failed."""
    if channel not in (AGENT, RECS):
        raise ValueError("unknown channel")
    try:
        body = event(payload)
    except ValidationError as e:
        # a bug, but best effort: a bad UI event never breaks the pipeline (tests/advisor/
        # test_ui_events.py runs every real publisher against the contract)
        log.error("ui event refused by the ui-event.v1 contract: %d errors", e.error_count())
        return False
    c = _client()
    if c is None:
        return False
    try:
        c.publish(channel, json.dumps(body, separators=(",", ":")))
    except Exception as e:
        log.warning("ui notify failed: %s", type(e).__name__)
        return False
    return True

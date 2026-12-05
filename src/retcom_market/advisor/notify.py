"""Best-effort live events for the web UI: publish small JSON messages on Redis pub/sub.

Channels match the backend (``retcom.system.events``): ``ui:agent`` (runs, activity) and
``ui:recs`` (recommendation created/changed). Without REDIS_URL, or if Redis is down, this is a
no-op: the database stays the source of truth and the UI also polls it."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from functools import lru_cache
from typing import Any

from retcom_market.advisor.settings import get_settings

log = logging.getLogger("retcom.advisor.notify")
AGENT = "ui:agent"
RECS = "ui:recs"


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
    c = _client()
    if c is None:
        return False
    body = {"at": datetime.now(UTC).isoformat(), **payload}
    try:
        c.publish(channel, json.dumps(body, default=str, separators=(",", ":")))
    except Exception as e:
        log.warning("ui notify failed: %s", type(e).__name__)
        return False
    return True

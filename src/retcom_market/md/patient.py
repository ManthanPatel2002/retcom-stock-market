"""Wait for a busy broker instead of failing. Read-only price requests only; this module holds no
client, so callers on the recommendation path never touch the broker module itself."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

from retcom_market.md.smartapi import SmartApiError

RETRY_WAITS_S = (10, 20, 40, 60)  # the broker throttles price requests in market hours
MAX_WAIT_S = 480  # for one whole scan: after that a missing symbol is left out, and counted
BUSY = frozenset({"rate_limited", "timeout", "http_403", "http_429", "http_502", "http_503"})


class BrokerBusy(Exception):
    """The broker stayed busy for as long as we were ready to wait."""


async def patient[T](
    call: Callable[[], Awaitable[T]],
    cache: dict[str, Any],
    sleep: Callable[[float], Awaitable[Any]] = asyncio.sleep,
    max_wait: float = MAX_WAIT_S,
) -> T | None:
    """Run one broker request; when the broker is busy, wait and ask again. None = gave up."""
    for wait in (*RETRY_WAITS_S, None):
        try:
            return await call()
        except SmartApiError as e:
            if e.kind not in BUSY:
                raise
            if wait is None or cache.get("waited", 0) + wait > max_wait:
                return None
            cache["waited"] = cache.get("waited", 0) + wait
            await sleep(wait)
    return None

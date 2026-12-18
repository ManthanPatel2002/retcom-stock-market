"""Resilience for provider calls: circuit breaker, retry with backoff and jitter, TTL cache, daily
quota and response-size cap. Rate limiting reuses ``md/ratelimit.py`` (``MemoryLimiter`` /
``RedisLimiter``), so every process shares one budget when Redis is available."""

from __future__ import annotations

import asyncio
import json
import random
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal, Protocol
from zoneinfo import ZoneInfo

from retcom_market.gateway.interfaces import ProviderError

IST = ZoneInfo("Asia/Kolkata")
BreakerState = Literal["closed", "open", "half_open"]


@dataclass
class CircuitBreaker:
    """Opens after ``threshold`` consecutive failures; after ``reset_after`` seconds one trial
    call is allowed (half-open); success closes it, failure opens it again."""

    threshold: int = 3
    reset_after: float = 60.0
    clock: Callable[[], float] = time.monotonic
    failures: int = 0
    opened_at: float | None = None

    @property
    def state(self) -> BreakerState:
        if self.opened_at is None:
            return "closed"
        return "half_open" if self.clock() - self.opened_at >= self.reset_after else "open"

    def allow(self) -> bool:
        return self.state != "open"

    def success(self) -> None:
        self.failures, self.opened_at = 0, None

    def failure(self) -> None:
        self.failures += 1
        if self.state == "half_open" or self.failures >= self.threshold:
            self.opened_at = self.clock()


async def retry[T](
    fn: Callable[[], Awaitable[T]],
    *,
    attempts: int = 3,
    base: float = 0.5,
    cap: float = 8.0,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    rng: random.Random | None = None,
) -> T:
    """Exponential backoff with full jitter. Only ``ProviderError(retryable=True)`` and timeouts
    are retried; everything else fails at once (a refused tool or bad data does not get better)."""
    r = rng or random.Random()  # noqa: S311  # backoff jitter, not cryptography
    for i in range(attempts):
        try:
            return await fn()
        except (ProviderError, TimeoutError) as e:
            retryable = isinstance(e, TimeoutError) or bool(getattr(e, "retryable", False))
            if not retryable or i == attempts - 1:
                raise
            await sleep(r.uniform(0, min(cap, base * 2**i)))
    raise AssertionError("unreachable")


class Cache(Protocol):
    async def get(self, key: str) -> Any | None: ...
    async def set(self, key: str, value: Any, ttl: int) -> None: ...


@dataclass
class MemoryCache:
    clock: Callable[[], float] = time.monotonic
    max_items: int = 2000
    _d: dict[str, tuple[float, Any]] = field(default_factory=dict)

    async def get(self, key: str) -> Any | None:
        hit = self._d.get(key)
        if hit is None:
            return None
        if hit[0] <= self.clock():
            self._d.pop(key, None)
            return None
        return hit[1]

    async def set(self, key: str, value: Any, ttl: int) -> None:
        if ttl <= 0:
            return
        if len(self._d) >= self.max_items:  # drop the entry that expires first
            self._d.pop(min(self._d, key=lambda k: self._d[k][0]))
        self._d[key] = (self.clock() + ttl, value)


class _RedisKV(Protocol):
    async def get(self, name: str) -> Any: ...
    async def set(self, name: str, value: str, ex: int | None = None) -> Any: ...


@dataclass
class RedisCache:
    """JSON values in Redis under ``gw:c:<key>`` (shared by the API and the worker)."""

    redis: _RedisKV

    async def get(self, key: str) -> Any | None:
        raw = await self.redis.get(f"gw:c:{key}")
        return None if raw is None else json.loads(raw)

    async def set(self, key: str, value: Any, ttl: int) -> None:
        if ttl > 0:
            await self.redis.set(f"gw:c:{key}", json.dumps(value, default=str), ex=ttl)


class QuotaStore(Protocol):
    async def incr(self, key: str) -> int: ...
    async def peek(self, key: str) -> int: ...


@dataclass
class MemoryQuotaStore:
    counts: dict[str, int] = field(default_factory=dict)

    async def incr(self, key: str) -> int:
        self.counts[key] = self.counts.get(key, 0) + 1
        return self.counts[key]

    async def peek(self, key: str) -> int:
        return self.counts.get(key, 0)


class _RedisCounter(Protocol):
    async def incr(self, name: str) -> int: ...
    async def expire(self, name: str, time: int) -> bool: ...
    async def get(self, name: str) -> Any: ...


@dataclass
class RedisQuotaStore:
    redis: _RedisCounter

    async def incr(self, key: str) -> int:
        n = int(await self.redis.incr(key))
        if n == 1:
            await self.redis.expire(key, 2 * 86400)
        return n

    async def peek(self, key: str) -> int:
        raw = await self.redis.get(key)
        return int(raw or 0)


@dataclass
class DailyQuota:
    """Calls per IST calendar day (a provider's free tier, e.g. 200/day). A call that would pass
    the limit is refused before it is made; the counter is shared through Redis when available."""

    provider: str
    limit: int | None
    store: QuotaStore
    now: Callable[[], datetime] = lambda: datetime.now(IST)

    def _key(self) -> str:
        return f"gw:q:{self.provider}:{self.now().astimezone(IST).date().isoformat()}"

    async def used(self) -> int:
        return await self.store.peek(self._key())

    async def take(self) -> None:
        if self.limit is None:
            return
        n = await self.store.incr(self._key())
        if n > self.limit:
            raise ProviderError(self.provider, "daily_quota_exhausted", f"limit {self.limit}")


def cap_size(provider: str, payload: str | bytes, max_bytes: int) -> None:
    size = len(payload.encode() if isinstance(payload, str) else payload)
    if size > max_bytes:
        raise ProviderError(provider, "response_too_large", f"{size} > {max_bytes} bytes")


async def with_timeout[T](provider: str, coro: Awaitable[T], seconds: float) -> T:
    try:
        return await asyncio.wait_for(coro, timeout=seconds)
    except TimeoutError as e:
        raise ProviderError(provider, "timeout", f"{seconds}s", retryable=True) from e

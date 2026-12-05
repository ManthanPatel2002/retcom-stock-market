"""Multi-window rate limiter (per second / minute / hour) per SmartAPI endpoint.

Limits are per Angel client code (SMARTAPI-NOTES §6), so every process must share one budget:
``RedisLimiter`` uses fixed-window counters in Redis; ``MemoryLimiter`` is for tests and single
process tools. Budgets are set below Angel's published limits to leave headroom.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Budget:
    per_second: int | None = None
    per_minute: int | None = None
    per_hour: int | None = None

    def windows(self) -> list[tuple[int, int]]:
        out = []
        for span, n in ((1, self.per_second), (60, self.per_minute), (3600, self.per_hour)):
            if n is not None:
                out.append((span, n))
        return out


# Endpoint key -> our budget (Angel's limit in the comment).
BUDGETS: dict[str, Budget] = {
    "login": Budget(per_second=1),  # 1/s
    "token": Budget(per_second=1, per_hour=900),  # 1/s, 1000/h
    "profile": Budget(per_second=2, per_hour=900),  # 3/s, 1000/h
    "candles": Budget(per_second=2, per_minute=35, per_hour=1800),  # 2/s, 40/min, 2000/h
    "oi": Budget(per_second=2, per_minute=35, per_hour=1800),  # shares candle limits (assumed)
    "quote": Budget(per_second=1, per_minute=450, per_hour=4500),  # docs conflict: 1/s vs 10/s
    "ltp": Budget(per_second=8, per_minute=450, per_hour=4500),  # 10/s
    "margin": Budget(per_second=8, per_minute=450, per_hour=4500),  # 10/s
    "greeks": Budget(per_second=1),  # 1/s
    "search": Budget(per_second=1),  # 1/s
    "misc": Budget(per_second=1),
}


class Limiter(Protocol):
    async def acquire(self, key: str) -> None: ...


class MemoryLimiter:
    """Sliding-log limiter for one process."""

    def __init__(
        self,
        budgets: dict[str, Budget] | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._budgets = budgets or BUDGETS
        self._log: dict[str, list[float]] = {}
        self._clock = clock
        self._sleep = sleep
        self._lock = asyncio.Lock()

    def wait_time(self, key: str, now: float) -> float:
        log = self._log.get(key, [])
        wait = 0.0
        for span, n in self._budgets.get(key, BUDGETS["misc"]).windows():
            recent = [t for t in log if now - t < span]
            if len(recent) >= n:
                wait = max(wait, span - (now - recent[-n]))
        return wait

    async def acquire(self, key: str) -> None:
        async with self._lock:
            while True:
                now = self._clock()
                w = self.wait_time(key, now)
                if w <= 0:
                    log = [t for t in self._log.get(key, []) if now - t < 3600]
                    log.append(now)
                    self._log[key] = log
                    return
                await self._sleep(w)


class _RedisLike(Protocol):
    async def incr(self, name: str) -> int: ...
    async def expire(self, name: str, time: int) -> bool: ...


class RedisLimiter:
    """Fixed-window counters shared through Redis: key ``rl:<endpoint>:<span>:<window>``."""

    def __init__(
        self,
        redis: _RedisLike,
        budgets: dict[str, Budget] | None = None,
        clock: Callable[[], float] = time.time,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._r = redis
        self._budgets = budgets or BUDGETS
        self._clock = clock
        self._sleep = sleep

    async def acquire(self, key: str) -> None:
        windows = self._budgets.get(key, BUDGETS["misc"]).windows()
        while True:
            now = self._clock()
            blocked = 0.0
            for span, n in windows:
                win = int(now // span)
                k = f"rl:{key}:{span}:{win}"
                count = await self._r.incr(k)
                if count == 1:
                    await self._r.expire(k, span + 1)
                if count > n:
                    blocked = max(blocked, (win + 1) * span - now)
            if blocked <= 0:
                return
            await self._sleep(min(blocked, 5.0) + 0.01)

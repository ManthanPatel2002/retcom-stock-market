"""md-service: the only process that talks to SmartAPI market data.

Live: 3 WebSocket connections planned from ``md:want`` (priority budget), ticks -> Redis (latest
+ stream) -> 1m candles -> Postgres; optional F&O recorder; every tick is also teed to a daily
gzip JSONL file so any day can be replayed through the paper engine (``replay`` source).
Replay: reads such a file and publishes ticks with the original timing (x ``speed``).
"""

from __future__ import annotations

import asyncio
import contextlib
import gzip
import logging
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import IO, Any, Protocol

from retcom_market.md import bus
from retcom_market.md.candles import CandleBuilder, MinuteBar
from retcom_market.md.subs import Plan, SubRequest, plan
from retcom_market.md.ws import FeedClient, Tick

log = logging.getLogger(__name__)


class RedisLike(Protocol):
    def pipeline(self, transaction: bool = ...) -> Any: ...
    async def hgetall(self, name: str) -> Any: ...
    async def hset(self, name: str, mapping: Any = ...) -> Any: ...


BarSink = Callable[[list[MinuteBar]], object]


class TickTee:
    """Appends ticks to ``<dir>/ticks-YYYYMMDD.jsonl.gz`` (UTC day)."""

    def __init__(self, directory: Path) -> None:
        self.dir = directory
        self._day: str | None = None
        self._fh: IO[str] | None = None

    def write(self, t: Tick) -> None:
        day = t.exch_ts.strftime("%Y%m%d")
        if day != self._day:
            self.close()
            self.dir.mkdir(parents=True, exist_ok=True)
            # Long-lived handle across calls; closed on day roll and in close().
            self._fh = gzip.open(  # noqa: SIM115
                self.dir / f"ticks-{day}.jsonl.gz", "at", encoding="utf-8"
            )
            self._day = day
        if self._fh is not None:
            self._fh.write(bus.tick_to_json(t) + "\n")

    def close(self) -> None:
        if self._fh is not None:
            self._fh.close()
            self._fh = None


async def replay_file(path: Path, speed: float = 0.0) -> AsyncIterator[Tick]:
    """Yield ticks from a tee file. ``speed`` 0 = as fast as possible; 1 = real time."""
    prev: datetime | None = None
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            t = bus.tick_from_json(line)
            if speed > 0 and prev is not None:
                gap = (t.exch_ts - prev).total_seconds() / speed
                if gap > 0:
                    await asyncio.sleep(min(gap, 5.0))
            prev = t.exch_ts
            yield t


@dataclass
class MdService:
    redis: RedisLike
    bar_sink: BarSink | None = None
    tee: TickTee | None = None
    builder: CandleBuilder = field(default_factory=CandleBuilder)
    latest: dict[str, Tick] = field(default_factory=dict)
    feeds: list[FeedClient] = field(default_factory=list)
    plan: Plan | None = None
    ticks_seen: int = 0
    source: str = "live"  # "live" | "replay" (shown in the UI as a REPLAY chip)
    last_tick_at: datetime | None = None

    async def on_tick(self, t: Tick) -> None:
        self.ticks_seen += 1
        self.last_tick_at = datetime.now(UTC)
        self.latest[t.token] = t
        if self.tee is not None:
            self.tee.write(t)
        js = bus.tick_to_json(t)
        pipe = self.redis.pipeline(transaction=False)
        pipe.set(bus.qkey(t.token), js, ex=86400)
        pipe.xadd(bus.TICKS, {"t": js}, maxlen=bus.STREAM_MAXLEN, approximate=True)
        done = self.builder.on_tick(t)
        for b in done:
            pipe.xadd(bus.BARS, {"b": bus.bar_to_json(b)}, maxlen=50_000, approximate=True)
        await pipe.execute()
        if done and self.bar_sink is not None:
            self.bar_sink(done)

    async def on_gap(self) -> None:
        self.builder.mark_gap()

    async def flush_bars(self, now: datetime) -> list[MinuteBar]:
        done = self.builder.flush(now)
        if done:
            pipe = self.redis.pipeline(transaction=False)
            for b in done:
                pipe.xadd(bus.BARS, {"b": bus.bar_to_json(b)}, maxlen=50_000, approximate=True)
            await pipe.execute()
            if self.bar_sink is not None:
                self.bar_sink(done)
        return done

    async def read_want(self) -> list[SubRequest]:
        raw = await self.redis.hgetall(bus.WANT)
        out: list[SubRequest] = []
        for client, val in (raw or {}).items():
            try:
                out.extend(bus.want_from_json(val))
            except (ValueError, KeyError, IndexError, TypeError):
                log.warning("ignoring bad want list from %s", str(client)[:40])
        return out

    async def apply_plan(self, p: Plan) -> None:
        """Diff the new plan against each feed's subscriptions (feeds are created by caller)."""
        for feed, conn in zip(self.feeds, p.conns, strict=False):
            want = {
                (m, ex, tok) for m, exs in conn.items() for ex, toks in exs.items() for tok in toks
            }
            have = {
                (m, ex, tok)
                for m, exs in feed.subs.by_mode.items()
                for ex, toks in exs.items()
                for tok in toks
            }
            for m, ex, tok in sorted(have - want):
                await feed.unsubscribe(m, ex, [tok])
            adds: dict[tuple[int, int], list[str]] = {}
            for m, ex, tok in sorted(want - have):
                adds.setdefault((m, ex), []).append(tok)
            for (m, ex), toks in adds.items():
                await feed.subscribe(m, ex, toks)
        self.plan = p

    async def write_status(self, now: datetime) -> None:
        connected = sum(1 for f in self.feeds if f.connected.is_set())
        await self.redis.hset(
            bus.STATUS,
            mapping={
                "connected": connected,
                "feeds": len(self.feeds),
                "subscribed": self.plan.total() if self.plan else 0,
                "dropped": len(self.plan.dropped) if self.plan else 0,
                "decode_errors": sum(f.decode_errors for f in self.feeds),
                "ticks": self.ticks_seen,
                "source": self.source,
                "last_tick": self.last_tick_at.isoformat() if self.last_tick_at else "",
                "updated": now.isoformat(),
            },
        )

    async def control_loop(self, stop: asyncio.Event) -> None:
        last_want: list[SubRequest] | None = None
        while not stop.is_set():
            now = datetime.now(UTC)
            await self.flush_bars(now)
            want = await self.read_want()
            if want != last_want and self.feeds:
                await self.apply_plan(plan(want, connections=len(self.feeds)))
                last_want = want
            await self.write_status(now)
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(stop.wait(), timeout=1.0)

    async def run_replay(self, ticks: AsyncIterator[Tick]) -> int:
        self.source = "replay"
        n = 0
        last_status: datetime | None = None
        async for t in ticks:
            await self.on_tick(t)
            n += 1
            now = datetime.now(UTC)
            # Time-based too: at real-time speed 500 ticks can take minutes (feed would look down).
            if n % 500 == 1 or last_status is None or (now - last_status).total_seconds() >= 5:
                await self.write_status(now)
                last_status = now
        await self.write_status(datetime.now(UTC))
        await self.flush_bars(datetime.max.replace(tzinfo=UTC))
        return n

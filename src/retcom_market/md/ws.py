"""SmartAPI WebSocket 2.0: binary packet decoder and a reconnecting client.

Packet layout (little-endian; SMARTAPI-NOTES §4): mode u8@0, exch u8@1, token 25B@2, seq i64@27,
exch_ts_ms i64@35, LTP i64@43 [LTP packet = 51 B]; last qty@51, ATP@59, volume@67,
total buy f64@75, total sell f64@83, O/H/L/C @91/99/107/115 [Quote = 123 B]; LTT@123, OI@131,
OI chg (garbage)@139, best-5 200B@147 (10 x {flag i16, qty i64, price i64, orders i16}: five buys
then five sells), upper circuit@347, lower@355, 52w high@363, 52w low@371 [SnapQuote = 379 B].
Prices are paise (/100); currency (exchange type 13) uses /10_000_000.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import random
import struct
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from retcom_market.sim.types import Level, Quote

log = logging.getLogger(__name__)

LTP, QUOTE, SNAP = 1, 2, 3
LEN = {LTP: 51, QUOTE: 123, SNAP: 379}
CURRENCY_TYPE = 13
MAX_TOKENS_PER_CONN = 1000
HEARTBEAT_S = 30


class PacketError(ValueError):
    pass


@dataclass(frozen=True)
class Tick:
    mode: int
    exchange_type: int
    token: str
    seq: int
    exch_ts: datetime
    ltp: Decimal
    last_qty: int = 0
    atp: Decimal | None = None
    volume: int = 0
    total_buy: Decimal | None = None
    total_sell: Decimal | None = None
    open: Decimal | None = None
    high: Decimal | None = None
    low: Decimal | None = None
    close: Decimal | None = None
    ltt: datetime | None = None
    oi: int = 0
    bids: tuple[Level, ...] = ()
    asks: tuple[Level, ...] = ()
    upper_circuit: Decimal | None = None
    lower_circuit: Decimal | None = None
    high_52w: Decimal | None = None
    low_52w: Decimal | None = None

    def to_quote(self) -> Quote:
        return Quote(
            self.token,
            self.exch_ts,
            self.ltp,
            self.bids,
            self.asks,
            self.volume,
            self.oi,
            self.upper_circuit,
            self.lower_circuit,
            self.close,
        )


def _ts(ms: int) -> datetime:
    return datetime.fromtimestamp(ms / 1000, tz=UTC)


def decode(buf: bytes) -> Tick:
    if len(buf) < 51:
        raise PacketError("short packet")
    mode, ex = buf[0], buf[1]
    if mode not in LEN or len(buf) < LEN[mode]:
        raise PacketError("bad mode/length")
    div = Decimal(10_000_000) if ex == CURRENCY_TYPE else Decimal(100)
    token = buf[2:27].split(b"\x00", 1)[0].decode("ascii", "strict")
    if not token.isdigit():
        raise PacketError("bad token")
    (seq, ets, ltp_raw) = struct.unpack_from("<qqq", buf, 27)

    def px(v: int) -> Decimal:
        return Decimal(v) / div

    base: dict[str, Any] = {
        "mode": mode,
        "exchange_type": ex,
        "token": token,
        "seq": seq,
        "exch_ts": _ts(ets),
        "ltp": px(ltp_raw),
    }
    if ltp_raw < 0:
        raise PacketError("negative price")
    if mode >= QUOTE:
        lq, atp, vol = struct.unpack_from("<qqq", buf, 51)
        tb, ts_ = struct.unpack_from("<dd", buf, 75)
        o, h, lo, c = struct.unpack_from("<qqqq", buf, 91)
        base.update(
            last_qty=lq,
            atp=px(atp),
            volume=vol,
            total_buy=Decimal(repr(tb)),
            total_sell=Decimal(repr(ts_)),
            open=px(o),
            high=px(h),
            low=px(lo),
            close=px(c),
        )
    if mode == SNAP:
        ltt, oi = struct.unpack_from("<qq", buf, 123)
        levels = []
        for i in range(10):
            _flag, q, p, _n = struct.unpack_from("<hqqh", buf, 147 + 20 * i)
            levels.append(Level(px(p), int(q)))
        bids = tuple(lv for lv in levels[:5] if lv.qty > 0 and lv.price > 0)
        asks = tuple(lv for lv in levels[5:] if lv.qty > 0 and lv.price > 0)
        uc, lc, h52, l52 = struct.unpack_from("<qqqq", buf, 347)
        base.update(
            ltt=_ts(ltt) if ltt > 0 else None,
            oi=oi,
            bids=bids,
            asks=asks,
            upper_circuit=px(uc) if uc > 0 else None,
            lower_circuit=px(lc) if lc > 0 else None,
            high_52w=px(h52),
            low_52w=px(l52),
        )
    return Tick(**base)


def encode_for_test(t: Tick) -> bytes:
    """Inverse of ``decode`` (test fixtures / replay files)."""
    div = Decimal(10_000_000) if t.exchange_type == CURRENCY_TYPE else Decimal(100)

    def raw(p: Decimal | None) -> int:
        return int((p or Decimal(0)) * div)

    buf = bytearray(LEN[t.mode])
    buf[0], buf[1] = t.mode, t.exchange_type
    tok = t.token.encode("ascii")
    buf[2 : 2 + len(tok)] = tok
    struct.pack_into("<qqq", buf, 27, t.seq, int(t.exch_ts.timestamp() * 1000), raw(t.ltp))
    if t.mode >= QUOTE:
        struct.pack_into("<qqq", buf, 51, t.last_qty, raw(t.atp), t.volume)
        struct.pack_into("<dd", buf, 75, float(t.total_buy or 0), float(t.total_sell or 0))
        struct.pack_into("<qqqq", buf, 91, raw(t.open), raw(t.high), raw(t.low), raw(t.close))
    if t.mode == SNAP:
        struct.pack_into("<qq", buf, 123, int(t.ltt.timestamp() * 1000) if t.ltt else 0, t.oi)
        bids = list(t.bids) + [Level(Decimal(0), 0)] * (5 - len(t.bids))
        asks = list(t.asks) + [Level(Decimal(0), 0)] * (5 - len(t.asks))
        for i, lv in enumerate(bids + asks):
            struct.pack_into(
                "<hqqh", buf, 147 + 20 * i, 1 if i < 5 else 0, lv.qty, raw(lv.price), 1
            )
        struct.pack_into(
            "<qqqq",
            buf,
            347,
            raw(t.upper_circuit),
            raw(t.lower_circuit),
            raw(t.high_52w),
            raw(t.low_52w),
        )
    return bytes(buf)


# ----------------------------------------------------------------------------- client
@dataclass
class Subscriptions:
    """mode -> exchangeType -> tokens. One mode per token (docs recommendation)."""

    by_mode: dict[int, dict[int, set[str]]] = field(default_factory=dict)

    def count(self) -> int:
        return sum(len(t) for m in self.by_mode.values() for t in m.values())

    def mode_of(self, token: str) -> int | None:
        for m, ex in self.by_mode.items():
            if any(token in t for t in ex.values()):
                return m
        return None

    def add(self, mode: int, exch: int, tokens: list[str]) -> list[str]:
        new = []
        for tok in tokens:
            cur = self.mode_of(tok)
            if cur is not None:
                if cur == mode:
                    continue
                self.remove(cur, exch, [tok])
            self.by_mode.setdefault(mode, {}).setdefault(exch, set()).add(tok)
            new.append(tok)
        return new

    def remove(self, mode: int, exch: int, tokens: list[str]) -> None:
        s = self.by_mode.get(mode, {}).get(exch, set())
        for tok in tokens:
            s.discard(tok)


def sub_message(
    action: int, mode: int, groups: dict[int, list[str]], cid: str = "retcom0001"
) -> str:
    return json.dumps(
        {
            "correlationID": cid[:10],
            "action": action,
            "params": {
                "mode": mode,
                "tokenList": [
                    {"exchangeType": ex, "tokens": toks} for ex, toks in groups.items() if toks
                ],
            },
        }
    )


TickHandler = Callable[[Tick], Awaitable[None]]


class FeedClient:
    """One WebSocket connection (<= 1000 subscriptions). Reconnects with jittered backoff and
    re-subscribes. ``on_gap`` is called after a reconnect so candles can be flagged."""

    def __init__(
        self,
        url: str,
        headers_factory: Callable[[], dict[str, str]],
        on_tick: TickHandler,
        on_gap: Callable[[], Awaitable[None]] | None = None,
        connect: Callable[..., Any] | None = None,
    ) -> None:
        self.url = url
        self._headers = headers_factory
        self._on_tick = on_tick
        self._on_gap = on_gap
        self.subs = Subscriptions()
        self._ws: Any = None
        self._stop = asyncio.Event()
        self._connect = connect
        self.decode_errors = 0
        self.connected = asyncio.Event()

    async def subscribe(self, mode: int, exch: int, tokens: list[str]) -> None:
        if self.subs.count() + len(tokens) > MAX_TOKENS_PER_CONN:
            raise ValueError("subscription budget exceeded for this connection")
        new = self.subs.add(mode, exch, tokens)
        if new and self._ws is not None:
            await self._ws.send(sub_message(1, mode, {exch: new}))

    async def unsubscribe(self, mode: int, exch: int, tokens: list[str]) -> None:
        self.subs.remove(mode, exch, tokens)
        if self._ws is not None and tokens:
            await self._ws.send(sub_message(0, mode, {exch: tokens}))

    async def _resubscribe(self) -> None:
        for mode, ex in self.subs.by_mode.items():
            groups = {e: sorted(t) for e, t in ex.items() if t}
            if groups:
                await self._ws.send(sub_message(1, mode, groups))

    async def _heartbeat(self) -> None:
        while True:
            await asyncio.sleep(HEARTBEAT_S)
            await self._ws.send("ping")

    async def run(self) -> None:
        if self._connect is None:
            from websockets.asyncio.client import connect as ws_connect

            self._connect = ws_connect
        backoff = 1.0
        first = True
        while not self._stop.is_set():
            try:
                async with self._connect(
                    self.url, additional_headers=self._headers(), max_size=2**20, ping_interval=None
                ) as ws:
                    self._ws = ws
                    self.connected.set()
                    backoff = 1.0
                    await self._resubscribe()
                    if not first and self._on_gap is not None:
                        await self._on_gap()
                    first = False
                    hb = asyncio.create_task(self._heartbeat())
                    try:
                        async for msg in ws:
                            if isinstance(msg, bytes):
                                try:
                                    await self._on_tick(decode(msg))
                                except PacketError:
                                    self.decode_errors += 1
                            elif msg != "pong":
                                log.warning("ws message: %s", str(msg)[:200])
                    finally:
                        hb.cancel()
                        with contextlib.suppress(asyncio.CancelledError):
                            await hb
            except Exception as e:
                log.warning("ws disconnected: %s", type(e).__name__)
            self._ws = None
            self.connected.clear()
            if self._stop.is_set():
                break
            await asyncio.sleep(backoff + random.uniform(0, backoff / 2))  # noqa: S311
            backoff = min(backoff * 2, 60.0)

    def stop(self) -> None:
        self._stop.set()

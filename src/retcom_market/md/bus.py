"""Redis contract between md-service (writer) and the backend paper engine / API (readers).

Keys:
- ``md:ticks``          stream; each entry ``{"t": <tick json>}``; capped (~200k entries).
- ``md:q:<token>``      latest tick json (string), TTL 1 day.
- ``md:bars``           stream of completed 1m bars.
- ``md:want``           hash ``<client>`` -> json list of [token, exchange_type, mode, priority];
                        md-service merges all clients and re-plans subscriptions.
- ``md:status``         hash: connected, subscribed, dropped, decode_errors, last_tick.
Decimals travel as strings; datetimes as ISO-8601 UTC. Readers validate before use.
"""

from __future__ import annotations

import json
from datetime import datetime
from decimal import Decimal
from typing import Any

from retcom_market.md.candles import MinuteBar
from retcom_market.md.subs import SubRequest
from retcom_market.md.ws import Tick
from retcom_market.sim.types import Level

TICKS = "md:ticks"
BARS = "md:bars"
WANT = "md:want"
STATUS = "md:status"
STREAM_MAXLEN = 200_000


def qkey(token: str) -> str:
    return f"md:q:{token}"


def _d(x: Decimal | None) -> str | None:
    return None if x is None else str(x)


def tick_to_json(t: Tick) -> str:
    return json.dumps(
        {
            "m": t.mode,
            "x": t.exchange_type,
            "k": t.token,
            "s": t.seq,
            "ts": t.exch_ts.isoformat(),
            "p": str(t.ltp),
            "v": t.volume,
            "oi": t.oi,
            "o": _d(t.open),
            "h": _d(t.high),
            "l": _d(t.low),
            "c": _d(t.close),
            "uc": _d(t.upper_circuit),
            "lc": _d(t.lower_circuit),
            "b": [[str(lv.price), lv.qty] for lv in t.bids],
            "a": [[str(lv.price), lv.qty] for lv in t.asks],
        },
        separators=(",", ":"),
    )


def _opt(v: Any) -> Decimal | None:
    return None if v is None else Decimal(str(v))


def tick_from_json(s: str | bytes) -> Tick:
    d = json.loads(s)
    if not isinstance(d, dict):
        raise ValueError("bad tick")
    token = str(d["k"])
    ltp = Decimal(str(d["p"]))
    if not token.isdigit() or ltp < 0:
        raise ValueError("bad tick")
    levels = [[Level(Decimal(str(p)), int(q)) for p, q in d.get(side, [])] for side in "ba"]
    return Tick(
        mode=int(d["m"]),
        exchange_type=int(d["x"]),
        token=token,
        seq=int(d["s"]),
        exch_ts=datetime.fromisoformat(d["ts"]),
        ltp=ltp,
        volume=int(d.get("v", 0)),
        oi=int(d.get("oi", 0)),
        open=_opt(d.get("o")),
        high=_opt(d.get("h")),
        low=_opt(d.get("l")),
        close=_opt(d.get("c")),
        upper_circuit=_opt(d.get("uc")),
        lower_circuit=_opt(d.get("lc")),
        bids=tuple(levels[0]),
        asks=tuple(levels[1]),
    )


def bar_to_json(b: MinuteBar) -> str:
    return json.dumps(
        {
            "k": b.token,
            "ts": b.ts.isoformat(),
            "o": str(b.open),
            "h": str(b.high),
            "l": str(b.low),
            "c": str(b.close),
            "v": b.volume,
            "oi": b.oi,
            "g": b.gap,
        },
        separators=(",", ":"),
    )


def want_to_json(reqs: list[SubRequest]) -> str:
    return json.dumps([[r.token, r.exchange_type, r.mode, r.priority] for r in reqs])


def want_from_json(s: str | bytes) -> list[SubRequest]:
    rows = json.loads(s)
    if not isinstance(rows, list) or len(rows) > 5000:
        raise ValueError("bad want list")
    out = []
    for r in rows:
        tok, ex, mode, pri = str(r[0]), int(r[1]), int(r[2]), int(r[3])
        if (
            not tok.isdigit()
            or ex not in (1, 2, 3, 4, 5, 7, 13)
            or mode not in (1, 2, 3)
            or not 0 <= pri <= 9
        ):
            raise ValueError("bad want row")
        out.append(SubRequest(tok, ex, mode, pri))
    return out

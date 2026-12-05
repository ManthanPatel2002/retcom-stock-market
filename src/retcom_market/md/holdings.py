"""Read-only broker holdings -> UI summary in Redis ``md:holdings`` (PLAN D3).

Only the read-only portfolio route is called (``SmartApiClient.holdings``). No account
identifiers are kept: just symbol, exchange, qty, average price, LTP, close and derived P&L.
[Uncertain] Angel One's response field names are not confirmed from official docs (the docs page
is client-rendered); rows missing a required field are dropped and counted in ``skipped`` so the
UI can show that data is missing instead of guessing. Money is Decimal, sent as strings (INR)."""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any, Protocol

log = logging.getLogger(__name__)
KEY = "md:holdings"
TTL_S = 900
POLL_S = 300
Q2 = Decimal("0.01")
MAX_ROWS = 500


class _Client(Protocol):
    async def holdings(self) -> list[dict[str, Any]]: ...


class _Redis(Protocol):
    async def set(self, name: str, value: str, ex: int | None = None) -> Any: ...


def _dec(v: Any) -> Decimal | None:
    if v is None or isinstance(v, bool):
        return None
    try:
        d = Decimal(str(v))
    except InvalidOperation:
        return None
    return d if d.is_finite() else None


def _q(d: Decimal) -> str:
    return str(d.quantize(Q2, rounding=ROUND_HALF_UP))


def summarize(rows: list[dict[str, Any]], now: datetime) -> dict[str, Any]:
    items: list[dict[str, Any]] = []
    skipped = 0
    invested = value = day = Decimal(0)
    for r in rows[:MAX_ROWS]:
        sym = r.get("tradingsymbol")
        qty = _dec(r.get("quantity"))
        avg = _dec(r.get("averageprice"))
        ltp = _dec(r.get("ltp"))
        close = _dec(r.get("close"))
        if not isinstance(sym, str) or not sym or qty is None or avg is None or ltp is None:
            skipped += 1
            continue
        if qty < 0 or avg < 0 or ltp < 0 or qty != qty.to_integral_value():
            skipped += 1
            continue
        inv, cur = avg * qty, ltp * qty
        invested += inv
        value += cur
        d = (ltp - close) * qty if close is not None and close > 0 else None
        if d is not None:
            day += d
        items.append(
            {
                "symbol": sym[:40],
                "exchange": str(r.get("exchange") or "")[:5],
                "qty": int(qty),
                "avg_price": _q(avg),
                "ltp": _q(ltp),
                "pnl": _q(cur - inv),
                "day_change": None if d is None else _q(d),
            }
        )
    items.sort(key=lambda x: Decimal(x["pnl"]), reverse=True)
    return {
        "as_of": now.isoformat(),
        "currency": "INR",
        "count": len(items),
        "skipped": skipped,
        "invested": _q(invested),
        "value": _q(value),
        "pnl": _q(value - invested),
        "pnl_pct": None if invested == 0 else _q((value - invested) / invested * 100),
        "day_change": _q(day),
        "items": items,
    }


async def poll_once(client: _Client, redis: _Redis, now: datetime | None = None) -> dict[str, Any]:
    doc = summarize(await client.holdings(), now or datetime.now(UTC))
    await redis.set(KEY, json.dumps(doc), ex=TTL_S)
    return doc


async def holdings_loop(client: _Client, redis: _Redis, stop: asyncio.Event) -> None:
    while not stop.is_set():
        try:
            await poll_once(client, redis)
        except Exception as e:  # keep the feed alive; log the class only (no account data)
            log.warning("holdings poll failed: %s", type(e).__name__)
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(stop.wait(), POLL_S)

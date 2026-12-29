"""Live loop for the F&O recorder: once a minute in NFO hours, (re)select ATM +/- 15 strikes for
the two nearest expiries of each underlying, ask md-service for them at priority 3 (SnapQuote),
and store a chain snapshot."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import Engine

from retcom_market.md import bus, store
from retcom_market.md.instruments import WS_EXCHANGE_TYPE
from retcom_market.md.recorder import chain_window, feed_live, nearest_expiries, snapshot_rows
from retcom_market.md.service import MdService
from retcom_market.md.subs import SubRequest
from retcom_market.md.ws import SNAP
from retcom_market.sim.rules import IST, load_rules
from retcom_market.sim.types import Exchange

log = logging.getLogger(__name__)
CLIENT = "recorder"


async def recorder_loop(
    svc: MdService, engine: Engine, redis: Any, underlyings: list[str], stop: asyncio.Event
) -> None:
    rules = load_rules()
    insts = store.load_instruments(engine, underlyings=underlyings)
    while not stop.is_set():
        now = datetime.now(UTC)
        today = now.astimezone(IST).date()
        sess = rules.session(Exchange.NFO, today)
        if sess is not None and sess.open <= now <= sess.close:
            want: list[SubRequest] = []
            rows: list[dict[str, Any]] = []
            for und in underlyings:
                opts = [i for i in insts if i.underlying == und and i.is_option]
                if not opts:
                    continue
                und_tok = opts[0].underlying_token
                spot_tick = svc.latest.get(und_tok) if und_tok else None
                spot: Decimal | None = spot_tick.ltp if spot_tick else None
                if und_tok:
                    cash = Exchange.BSE if opts[0].exchange is Exchange.BFO else Exchange.NSE
                    ex = WS_EXCHANGE_TYPE[cash]
                    want.append(SubRequest(und_tok, ex, SNAP, 2))
                if spot is None:
                    continue
                for exp in nearest_expiries(opts, und, today):
                    win = chain_window(opts, und, exp, spot)
                    want += [
                        SubRequest(o.token, WS_EXCHANGE_TYPE[o.exchange], SNAP, 3) for o in win
                    ]
                    if feed_live(spot_tick, now):
                        rows += snapshot_rows(
                            now.replace(second=0, microsecond=0), win, svc.latest, spot, today
                        )
            await redis.hset(bus.WANT, mapping={CLIENT: bus.want_to_json(want)})
            if rows:
                await asyncio.to_thread(store.insert_chain, engine, rows)
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(stop.wait(), timeout=60.0)

"""F&O recorder (D6): we build our own option-chain history because SmartAPI gives no expired
contract data. Picks strikes around ATM for chosen underlyings/expiries, and turns the latest
ticks into ``md.chain_snapshots`` rows once a minute. IV is computed with our own Black-76
(``sim.pricing``), marked as ours."""

from __future__ import annotations

import math
from collections.abc import Iterable
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

from retcom_market.md.ws import Tick
from retcom_market.sim.pricing import implied_vol, to_dec
from retcom_market.sim.rules import IST
from retcom_market.sim.types import Instrument, Kind

RISK_FREE = 0.065
MAX_SPOT_AGE = timedelta(seconds=120)  # index ticks are constant: older = the feed is down


def nearest_expiries(
    insts: Iterable[Instrument], underlying: str, today: date, count: int = 2
) -> list[date]:
    exps = sorted(
        {
            i.expiry
            for i in insts
            if i.is_option
            and i.underlying == underlying
            and i.expiry is not None
            and i.expiry >= today
        }
    )
    return exps[:count]


def chain_window(
    insts: Iterable[Instrument],
    underlying: str,
    expiry: date,
    spot: Decimal,
    strikes_each_side: int = 15,
) -> list[Instrument]:
    """CE+PE for the N strikes below and above spot."""
    opts = [i for i in insts if i.is_option and i.underlying == underlying and i.expiry == expiry]
    strikes = sorted({i.strike for i in opts if i.strike is not None})
    if not strikes:
        return []
    atm = min(range(len(strikes)), key=lambda k: abs(strikes[k] - spot))
    lo, hi = max(atm - strikes_each_side, 0), atm + strikes_each_side + 1
    chosen = set(strikes[lo:hi])
    return sorted((i for i in opts if i.strike in chosen), key=lambda i: (i.strike, i.kind.value))


def feed_live(spot: Tick | None, now: datetime) -> bool:
    """False when the underlying's last tick is old: a chain saved then would be stale prices
    under a new time."""
    return spot is not None and spot.ltp > 0 and now - spot.exch_ts <= MAX_SPOT_AGE


def snapshot_rows(
    now: datetime,
    options: Iterable[Instrument],
    ticks: dict[str, Tick],
    spot: Decimal | None,
    today: date,
) -> list[dict[str, Any]]:
    rows = []
    for o in options:
        t = ticks.get(o.token)
        if t is None or o.strike is None or o.expiry is None or t.ltp <= 0:
            continue
        if t.exch_ts.astimezone(IST).date() != today:  # not quoted yet today
            continue
        iv = None
        if spot is not None and spot > 0:
            ty = (max((o.expiry - today).days, 0) + 0.5) / 365.0
            fwd = float(spot) * math.exp(RISK_FREE * ty)  # Black-76 on the implied forward
            v = implied_vol(float(t.ltp), fwd, float(o.strike), ty, RISK_FREE, o.kind is Kind.CE)
            iv = to_dec(v, "0.000001") if v is not None else None
        bid = t.bids[0] if t.bids else None
        ask = t.asks[0] if t.asks else None
        rows.append(
            {
                "ts": now,
                "token": o.token,
                "underlying": o.underlying,
                "expiry": o.expiry,
                "strike": o.strike,
                "opt": o.kind.value,
                "ltp": t.ltp,
                "bid": bid.price if bid else None,
                "ask": ask.price if ask else None,
                "bid_qty": bid.qty if bid else 0,
                "ask_qty": ask.qty if ask else 0,
                "volume": t.volume,
                "oi": t.oi,
                "underlying_px": spot,
                "iv": iv,
            }
        )
    return rows

"""Option chain from Angel One SmartAPI (replaces the Upstox chain; read-only data endpoints).

Contracts come from ``md.instruments`` (the daily scrip-master sync); prices from the quote API in
FULL mode (best bid/ask from depth, open interest, volume; ≤ 50 tokens per call); implied
volatility from the option-greeks API. The quote API has no previous-day OI, so ``oi_change`` is
0 and ``oi_change_available`` is False: change-of-OI analytics are skipped, never faked.
The expiry used is the nearest one present in the instrument master (the exchange's truth), not a
computed weekday.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import select
from sqlalchemy.engine import Engine

from retcom_market.advisor import options as op
from retcom_market.advisor.data.angel import INDEX_TOKENS
from retcom_market.md import db as mdb
from retcom_market.md.smartapi import FullQuote, SmartApiClient, SmartApiError

DERIV_EXCHANGE = {"NSE": "NFO", "BSE": "BFO"}
QUOTE_BATCH = 50
ZERO = Decimal(0)


class OptionDataError(RuntimeError):
    """Chain could not be built (no contracts, no spot, broker error)."""


@dataclass(frozen=True)
class Contract:
    token: str
    strike: Decimal
    kind: str  # CE | PE
    lot_size: int


@dataclass(frozen=True)
class AngelChain:
    chain: op.Chain
    expiry: date
    oi_change_available: bool = False


def _dec(v: Any) -> Decimal | None:
    if v is None or v == "":
        return None
    try:
        d = Decimal(str(v))
    except (InvalidOperation, ValueError):
        return None
    return d if d.is_finite() else None


def nearest_expiry(engine: Engine, underlying: str, exch: str, today: date) -> date | None:
    inst = mdb.Instrument
    q = (
        select(inst.expiry)
        .where(
            inst.active,
            inst.exchange == exch,
            inst.underlying == underlying,
            inst.kind.in_(("CE", "PE")),
            inst.expiry >= today,
        )
        .order_by(inst.expiry)
        .limit(1)
    )
    with engine.connect() as c:
        got = c.execute(q).scalar()
    return got if isinstance(got, date) else None


def contracts(engine: Engine, underlying: str, exch: str, expiry: date) -> list[Contract]:
    inst = mdb.Instrument
    q = select(inst.token, inst.strike, inst.kind, inst.lot_size).where(
        inst.active,
        inst.exchange == exch,
        inst.underlying == underlying,
        inst.expiry == expiry,
        inst.kind.in_(("CE", "PE")),
    )
    with engine.connect() as c:
        return [
            Contract(str(t), Decimal(k), str(kind), int(lot))
            for t, k, kind, lot in c.execute(q)
            if k is not None
        ]


def around_atm(cs: Sequence[Contract], spot: Decimal, n: int) -> list[Contract]:
    """Contracts for the ``n`` strikes on each side of the strike nearest to spot."""
    ks = sorted({c.strike for c in cs})
    if not ks:
        return []
    i = min(range(len(ks)), key=lambda j: (abs(ks[j] - spot), ks[j]))
    keep = set(ks[max(0, i - n) : i + n + 1])
    return [c for c in cs if c.strike in keep]


def greeks_iv(rows: Iterable[dict[str, Any]]) -> dict[tuple[Decimal, str], Decimal]:
    """optionGreek rows -> {(strike, CE|PE): IV %}. Missing/negative values are skipped."""
    out: dict[tuple[Decimal, str], Decimal] = {}
    for r in rows:
        k = _dec(r.get("strikePrice"))
        iv = _dec(r.get("impliedVolatility"))
        t = str(r.get("optionType", "")).upper()
        if k is None or iv is None or iv < 0 or t not in ("CE", "PE"):
            continue
        out[(k, t)] = iv
    return out


def to_quote(q: FullQuote | None, lot: int, iv: Decimal | None) -> op.Quote:
    if q is None:
        return op.Quote(ZERO, ZERO, 0, 0, 0, iv)
    d = q.depth
    bid = d.buy[0].price if d and d.buy else ZERO
    ask = d.sell[0].price if d and d.sell else ZERO
    lot = max(1, lot)
    return op.Quote(
        bid=bid,
        ask=ask,
        oi=(q.opnInterest or 0) // lot,
        oi_change=0,
        volume=(q.tradeVolume or 0) // lot,
        iv=iv,
    )


def build_chain(
    underlying: str,
    spot: Decimal,
    cs: Sequence[Contract],
    quotes: dict[str, FullQuote],
    ivs: dict[tuple[Decimal, str], Decimal],
) -> op.Chain:
    if not cs:
        raise OptionDataError("no_contracts")
    lot = cs[0].lot_size
    by: dict[Decimal, dict[str, Contract]] = {}
    for c in cs:
        by.setdefault(c.strike, {})[c.kind] = c
    strikes = []
    for k in sorted(by):
        ce, pe = by[k].get("CE"), by[k].get("PE")
        if ce is None or pe is None:
            continue
        strikes.append(
            op.Strike(
                k,
                to_quote(quotes.get(ce.token), lot, ivs.get((k, "CE"))),
                to_quote(quotes.get(pe.token), lot, ivs.get((k, "PE"))),
            )
        )
    return op.Chain(underlying, spot, lot, tuple(strikes), is_index=underlying in INDEX_TOKENS)


class AngelOptions:
    def __init__(self, engine: Engine, client_factory: Callable[[], SmartApiClient]) -> None:
        self.engine, self.factory = engine, client_factory

    async def chain(self, underlying: str, today: date, strikes_each_side: int = 10) -> AngelChain:
        u = underlying.upper()
        if u not in INDEX_TOKENS:
            raise OptionDataError("unsupported_underlying")
        spot_exch, spot_tok = INDEX_TOKENS[u]
        exch = DERIV_EXCHANGE[spot_exch]
        exp = nearest_expiry(self.engine, u, exch, today)
        if exp is None:
            raise OptionDataError("no_expiry_in_master")
        c = self.factory()
        try:
            await c.login()
            sq = await c.quotes("LTP", {spot_exch: [spot_tok]})
            if not sq or sq[0].ltp <= 0:
                raise OptionDataError("no_spot")
            spot = sq[0].ltp
            cs = around_atm(contracts(self.engine, u, exch, exp), spot, strikes_each_side)
            toks = [x.token for x in cs]
            quotes: dict[str, FullQuote] = {}
            for i in range(0, len(toks), QUOTE_BATCH):
                for q in await c.quotes("FULL", {exch: toks[i : i + QUOTE_BATCH]}):
                    quotes[q.symbolToken] = q
            try:
                ivs = greeks_iv(await c.option_greeks(u, exp.strftime("%d%b%Y").upper()))
            except SmartApiError:
                ivs = {}  # IV is optional: the chain is still usable, IV fields stay None
            await c.logout()
        except SmartApiError as e:
            raise OptionDataError(f"broker:{e}") from e
        finally:
            await c.close()
        return AngelChain(build_chain(u, spot, cs, quotes, ivs), exp)

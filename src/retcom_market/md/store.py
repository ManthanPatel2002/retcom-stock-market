"""Persistence for ``md``: idempotent upserts (ON CONFLICT) via SQLAlchemy Core - no raw SQL
strings with values. Historical candles never overwrite live ones unless the live bar has a gap."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import Engine, Table, select, update
from sqlalchemy.dialects.postgresql import insert

from retcom_market.md import db
from retcom_market.md.candles import Candle, MinuteBar
from retcom_market.sim.types import Exchange, Instrument, Kind, Settlement

BATCH = 2000


def _table(model: type[db.Base]) -> Table:
    t = model.__table__
    if not isinstance(t, Table):
        raise TypeError("mapped class without a Table")
    return t


def _chunks(rows: Sequence[dict[str, Any]]) -> Iterable[Sequence[dict[str, Any]]]:
    for i in range(0, len(rows), BATCH):
        yield rows[i : i + BATCH]


def upsert_instruments(engine: Engine, insts: Sequence[Instrument], now: datetime) -> int:
    rows = [
        {
            "token": i.token,
            "exchange": i.exchange.value,
            "kind": i.kind.value,
            "symbol": i.symbol,
            "underlying": i.underlying,
            "name": i.name[:100],
            "lot_size": i.lot_size,
            "tick_size": i.tick_size,
            "expiry": i.expiry,
            "strike": i.strike,
            "multiplier": i.multiplier,
            "settlement": i.settlement.value,
            "underlying_token": i.underlying_token,
            "is_index_underlying": i.is_index_underlying,
            "active": True,
            "updated_at": now,
        }
        for i in insts
    ]
    t = _table(db.Instrument)
    with engine.begin() as c:
        # Contracts missing from today's master are deactivated, not deleted (history keeps FKs).
        c.execute(update(t).where(t.c.updated_at < now).values(active=False))
        for ch in _chunks(rows):
            st = insert(t).values(list(ch))
            cols = {k: st.excluded[k] for k in ch[0] if k not in ("token", "exchange")}
            c.execute(st.on_conflict_do_update(index_elements=["token", "exchange"], set_=cols))
    return len(rows)


def upsert_live_bars(engine: Engine, exchange_of: dict[str, str], bars: Sequence[MinuteBar]) -> int:
    rows = [
        {
            "token": b.token,
            "exchange": exchange_of[b.token],
            "ts": b.ts,
            "open": b.open,
            "high": b.high,
            "low": b.low,
            "close": b.close,
            "volume": b.volume,
            "oi": b.oi,
            "source": "live",
            "gap": b.gap,
        }
        for b in bars
        if b.token in exchange_of
    ]
    if not rows:
        return 0
    t = _table(db.Candle1m)
    with engine.begin() as c:
        for ch in _chunks(rows):
            st = insert(t).values(list(ch))
            c.execute(st.on_conflict_do_nothing(index_elements=["token", "exchange", "ts"]))
    return len(rows)


def upsert_hist_candles(
    engine: Engine, token: str, exchange: str, candles: Sequence[Candle], daily: bool
) -> int:
    if not candles:
        return 0
    t = _table(db.Candle1d if daily else db.Candle1m)
    rows = [
        {
            "token": token,
            "exchange": exchange,
            "ts": k.ts,
            "open": k.open,
            "high": k.high,
            "low": k.low,
            "close": k.close,
            "volume": k.volume,
            "oi": 0,
            "source": "hist",
            "gap": False,
        }
        for k in candles
    ]
    with engine.begin() as c:
        for ch in _chunks(rows):
            st = insert(t).values(list(ch))
            # Historical data repairs gapped live bars; clean live bars are kept as recorded.
            c.execute(
                st.on_conflict_do_update(
                    index_elements=["token", "exchange", "ts"],
                    set_={
                        k: st.excluded[k]
                        for k in ("open", "high", "low", "close", "volume", "source", "gap")
                    },
                    where=(t.c.gap.is_(True)) | (t.c.source == "hist"),
                )
            )
    return len(rows)


def insert_chain(engine: Engine, rows: Sequence[dict[str, Any]]) -> int:
    if not rows:
        return 0
    t = _table(db.ChainSnapshot)
    with engine.begin() as c:
        for ch in _chunks(rows):
            c.execute(
                insert(t).values(list(ch)).on_conflict_do_nothing(index_elements=["ts", "token"])
            )
    return len(rows)


def get_sync(engine: Engine, token: str, exchange: str, interval: str) -> datetime | None:
    t = _table(db.SyncState)
    with engine.connect() as c:
        return c.execute(
            select(t.c.done_until).where(
                t.c.token == token, t.c.exchange == exchange, t.c.interval == interval
            )
        ).scalar()


def set_sync(
    engine: Engine,
    token: str,
    exchange: str,
    interval: str,
    until: datetime,
    now: datetime,
    failed: bool = False,
) -> None:
    t = _table(db.SyncState)
    st = insert(t).values(
        token=token,
        exchange=exchange,
        interval=interval,
        done_until=until,
        failures=1 if failed else 0,
        updated_at=now,
    )
    with engine.begin() as c:
        c.execute(
            st.on_conflict_do_update(
                index_elements=["token", "exchange", "interval"],
                set_={
                    "done_until": until if not failed else t.c.done_until,
                    "failures": (t.c.failures + 1) if failed else 0,
                    "updated_at": now,
                },
            )
        )


def load_instruments(
    engine: Engine,
    *,
    tokens: Iterable[str] | None = None,
    underlyings: Iterable[str] | None = None,
    active_only: bool = True,
) -> list[Instrument]:
    """Rows of ``md.instruments`` -> ``sim`` instruments, filtered by token and/or underlying."""
    t = _table(db.Instrument)
    q = select(t)
    if active_only:
        q = q.where(t.c.active)
    if tokens is not None:
        q = q.where(t.c.token.in_(list(tokens)))
    if underlyings is not None:
        q = q.where(t.c.underlying.in_(list(underlyings)))
    with engine.connect() as c:
        return [
            Instrument(
                token=r.token,
                exchange=Exchange(r.exchange),
                kind=Kind(r.kind),
                symbol=r.symbol,
                underlying=r.underlying,
                lot_size=r.lot_size,
                tick_size=r.tick_size,
                expiry=r.expiry,
                strike=r.strike,
                multiplier=r.multiplier,
                settlement=Settlement(r.settlement),
                underlying_token=r.underlying_token,
                is_index_underlying=r.is_index_underlying,
                name=r.name,
            )
            for r in c.execute(q)
        ]

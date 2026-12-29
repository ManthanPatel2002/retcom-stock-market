"""Loaders that turn stored market data into specialist inputs. Shared by the research sessions and
the backend's advisor chat, so both read a chain the same way."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from retcom_market.advisor.options import Chain, Quote, Strike
from retcom_market.md import db as mdb
from retcom_market.specialists.inputs import ChainInput


def option_chain(db: Session, underlying: str, now: datetime) -> ChainInput | None:
    """The nearest expiry of the latest stored chain snapshot, or None when there is none."""
    cs = mdb.ChainSnapshot
    ts = db.scalar(select(func.max(cs.ts)).where(cs.underlying == underlying, cs.ts <= now))
    if ts is None:
        return None
    rows = db.scalars(select(cs).where(cs.underlying == underlying, cs.ts == ts)).all()
    expiry = min(r.expiry for r in rows)
    rows = [r for r in rows if r.expiry == expiry]
    inst = mdb.Instrument
    lot = db.scalar(select(inst.lot_size).where(inst.token.in_([r.token for r in rows])).limit(1))
    spot = next((r.underlying_px for r in rows if r.underlying_px), None)
    if not lot or spot is None or spot <= 0:
        return None
    by_strike: dict[Decimal, dict[str, Quote]] = {}
    for r in rows:
        by_strike.setdefault(r.strike, {})[r.opt] = Quote(
            bid=r.bid or Decimal(0),
            ask=r.ask or Decimal(0),
            oi=int(r.oi),
            oi_change=0,
            volume=int(r.volume),
            iv=None if r.iv is None else r.iv * 100,
        )
    strikes = tuple(
        Strike(strike=k, call=v["CE"], put=v["PE"])
        for k, v in sorted(by_strike.items())
        if "CE" in v and "PE" in v
    )
    if not strikes:
        return None
    is_index = bool(
        db.scalar(
            select(inst.is_index_underlying).where(inst.token.in_([r.token for r in rows])).limit(1)
        )
    )
    chain = Chain(
        underlying=underlying, spot=spot, lot_size=int(lot), strikes=strikes, is_index=is_index
    )
    return ChainInput(
        chain=chain,
        expiry=expiry,
        fetched_at=ts,
        snapshot_id=f"chain:{underlying}:{ts.astimezone(UTC).isoformat()}",
    )

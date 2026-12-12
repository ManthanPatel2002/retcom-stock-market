"""Engine state <-> JSON-safe dict (no pickle). Used by the paper-engine service for warm start.

Saved: accounts (ledger, positions, holdings, margin, DP days), limits, orders, GTTs, attached-exit
and trailing state, idempotency keys, id sequence, day-start equity, MIS leverage, flags.
Not saved: instruments (reloaded from ``md.instruments``) and quotes (they come back from the feed).
Final orders older than ``keep_since`` are pruned (they live in the DB history tables).
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from retcom_market.sim.account import Account, Entry, Holding, LedgerEntry, Position
from retcom_market.sim.engine import AccountLimits, Engine, Exits, Gtt, OrderRequest, _Trail
from retcom_market.sim.types import Order, OrderStatus, OrderType, Product, Side, Validity

VERSION = 1


def _d(x: Decimal | None) -> str | None:
    return None if x is None else str(x)


def _pd(x: Any) -> Decimal | None:
    return None if x is None else Decimal(str(x))


def _dt(x: datetime | None) -> str | None:
    return None if x is None else x.isoformat()


def _pdt(x: Any) -> datetime | None:
    return None if x is None else datetime.fromisoformat(str(x))


def _req(r: OrderRequest) -> dict[str, Any]:
    return {
        "account_id": r.account_id,
        "token": r.token,
        "side": r.side.value,
        "qty": r.qty,
        "order_type": r.order_type.value,
        "product": r.product.value,
        "validity": r.validity.value,
        "price": _d(r.price),
        "trigger": _d(r.trigger),
        "ttl_offset": _d(r.ttl_offset),
        "exits": _exits(r.exits) if r.exits else None,
        "tag": r.tag,
        "client_key": r.client_key,
        "amo": r.amo,
    }


def _preq(d: dict[str, Any]) -> OrderRequest:
    return OrderRequest(
        account_id=str(d["account_id"]),
        token=str(d["token"]),
        side=Side(d["side"]),
        qty=int(d["qty"]),
        order_type=OrderType(d["order_type"]),
        product=Product(d["product"]),
        validity=Validity(d["validity"]),
        price=_pd(d["price"]),
        trigger=_pd(d["trigger"]),
        ttl_offset=_pd(d["ttl_offset"]),
        exits=_pexits(d["exits"]) if d["exits"] else None,
        tag=str(d["tag"]),
        client_key=d["client_key"],
        amo=bool(d["amo"]),
    )


def _exits(e: Exits) -> dict[str, Any]:
    return {"target": _d(e.target), "stop": _d(e.stop), "trail": _d(e.trail)}


def _pexits(d: dict[str, Any]) -> Exits:
    return Exits(_pd(d["target"]), _pd(d["stop"]), _pd(d["trail"]))


def order_to_dict(o: Order) -> dict[str, Any]:
    return {
        "id": o.id,
        "account_id": o.account_id,
        "token": o.token,
        "side": o.side.value,
        "qty": o.qty,
        "order_type": o.order_type.value,
        "product": o.product.value,
        "created_at": _dt(o.created_at),
        "validity": o.validity.value,
        "price": _d(o.price),
        "trigger": _d(o.trigger),
        "ttl_offset": _d(o.ttl_offset),
        "status": o.status.value,
        "filled_qty": o.filled_qty,
        "avg_price": str(o.avg_price),
        "reject_reason": o.reject_reason,
        "tag": o.tag,
        "parent_id": o.parent_id,
        "oco_group": o.oco_group,
        "is_amo": o.is_amo,
        "triggered": o.triggered,
        "updated_at": _dt(o.updated_at),
        "brokerage_charged": str(o.brokerage_charged),
        "value_filled": str(o.value_filled),
    }


def order_from_dict(d: dict[str, Any]) -> Order:
    created = _pdt(d["created_at"])
    if created is None:
        raise ValueError("order without created_at")
    return Order(
        id=str(d["id"]),
        account_id=str(d["account_id"]),
        token=str(d["token"]),
        side=Side(d["side"]),
        qty=int(d["qty"]),
        order_type=OrderType(d["order_type"]),
        product=Product(d["product"]),
        created_at=created,
        validity=Validity(d["validity"]),
        price=_pd(d["price"]),
        trigger=_pd(d["trigger"]),
        ttl_offset=_pd(d["ttl_offset"]),
        status=OrderStatus(d["status"]),
        filled_qty=int(d["filled_qty"]),
        avg_price=Decimal(d["avg_price"]),
        reject_reason=str(d["reject_reason"]),
        tag=str(d["tag"]),
        parent_id=d["parent_id"],
        oco_group=d["oco_group"],
        is_amo=bool(d["is_amo"]),
        triggered=bool(d["triggered"]),
        updated_at=_pdt(d["updated_at"]),
        brokerage_charged=Decimal(d["brokerage_charged"]),
        value_filled=Decimal(d["value_filled"]),
    )


def _account(a: Account) -> dict[str, Any]:
    return {
        "id": a.id,
        "broker": a.broker,
        "currency": a.currency,
        "margin_used": str(a.margin_used),
        "ledger": [
            [_dt(e.ts), e.kind.value, str(e.amount), e.ref, e.note, e.currency] for e in a.ledger
        ],
        "positions": [
            {
                "token": p.token,
                "product": p.product.value,
                "qty": p.qty,
                "avg_price": str(p.avg_price),
                "ref_price": str(p.ref_price),
                "realized": str(p.realized),
                "charges": str(p.charges),
                "buy_qty": p.buy_qty,
                "sell_qty": p.sell_qty,
                "buy_value": str(p.buy_value),
                "sell_value": str(p.sell_value),
                "opened_at": _dt(p.opened_at),
            }
            for p in a.positions.values()
        ],
        "holdings": [
            {
                "token": h.token,
                "qty": h.qty,
                "t1_qty": h.t1_qty,
                "avg_price": str(h.avg_price),
                "realized": str(h.realized),
            }
            for h in a.holdings.values()
        ],
        "dp_charged": sorted([t, d.isoformat()] for t, d in a.dp_charged),
    }


def _paccount(d: dict[str, Any]) -> Account:
    a = Account(str(d["id"]), broker=str(d["broker"]), currency=str(d["currency"]))
    a.margin_used = Decimal(d["margin_used"])
    for ts, kind, amt, ref, note, cur in d["ledger"]:
        a.ledger.append(
            LedgerEntry(datetime.fromisoformat(ts), Entry(kind), Decimal(amt), ref, note, cur)
        )
    for p in d["positions"]:
        pos = Position(
            token=p["token"],
            product=Product(p["product"]),
            qty=int(p["qty"]),
            avg_price=Decimal(p["avg_price"]),
            ref_price=Decimal(p["ref_price"]),
            realized=Decimal(p["realized"]),
            charges=Decimal(p["charges"]),
            buy_qty=int(p["buy_qty"]),
            sell_qty=int(p["sell_qty"]),
            buy_value=Decimal(p["buy_value"]),
            sell_value=Decimal(p["sell_value"]),
            opened_at=_pdt(p["opened_at"]),
        )
        a.positions[(pos.token, pos.product)] = pos
    for h in d["holdings"]:
        a.holdings[h["token"]] = Holding(
            h["token"],
            int(h["qty"]),
            int(h["t1_qty"]),
            Decimal(h["avg_price"]),
            Decimal(h["realized"]),
        )
    a.dp_charged = {(t, date.fromisoformat(x)) for t, x in d["dp_charged"]}
    return a


def dump(eng: Engine, keep_since: datetime | None = None) -> dict[str, Any]:
    def keep(o: Order) -> bool:
        if keep_since is None or not o.status.is_final:
            return True
        return (o.updated_at or o.created_at) >= keep_since

    orders = {k: o for k, o in eng.orders.items() if keep(o)}
    return {
        "version": VERSION,
        "seq": eng._seq,
        "accounts": [_account(a) for a in eng.accounts.values()],
        "limits": {
            k: {
                "max_order_value": _d(v.max_order_value),
                "max_open_orders": v.max_open_orders,
                "daily_loss_limit": _d(v.daily_loss_limit),
                "kill_switch": v.kill_switch,
                "loss_breached_at": _dt(v.loss_breached_at),
            }
            for k, v in eng.limits.items()
        },
        "orders": [order_to_dict(o) for o in orders.values()],
        "gtts": [
            {
                "id": g.id,
                "account_id": g.account_id,
                "token": g.token,
                "created_at": _dt(g.created_at),
                "expires_at": _dt(g.expires_at),
                "legs": [[str(px), _req(r)] for px, r in g.legs],
                "last_ltp": _d(g.last_ltp),
                "status": g.status,
            }
            for g in eng.gtts.values()
            if g.status == "ACTIVE"
        ],
        "exits": {k: _exits(v) for k, v in eng._exits.items() if k in orders},
        "trails": {k: [str(v.best), str(v.points)] for k, v in eng._trails.items() if k in orders},
        "client_keys": [[a, c, oid] for (a, c), oid in eng._client_keys.items() if oid in orders],
        "day_start_equity": {k: str(v) for k, v in eng._day_start_equity.items()},
        "mis_leverage": {k: str(v) for k, v in eng.mis_leverage.items()},
        "flags": {k: sorted(v) for k, v in eng.flags.items()},
    }


def restore(eng: Engine, d: dict[str, Any]) -> None:
    """Load a snapshot into an engine that already has its instruments (and no accounts)."""
    if d.get("version") != VERSION:
        raise ValueError("unsupported snapshot version")
    if eng.accounts or eng.orders:
        raise ValueError("restore into an empty engine")
    eng._seq = int(d["seq"])
    for a in d["accounts"]:
        acc = _paccount(a)
        eng.accounts[acc.id] = acc
    for k, v in d["limits"].items():
        eng.limits[k] = AccountLimits(
            _pd(v["max_order_value"]),
            int(v["max_open_orders"]),
            _pd(v["daily_loss_limit"]),
            bool(v["kill_switch"]),
            # absent in snapshots written before M1 (2026-12-12): not breached
            _pdt(v.get("loss_breached_at")),
        )
    for o in d["orders"]:
        order = order_from_dict(o)
        eng.orders[order.id] = order
    for g in d["gtts"]:
        created, expires = _pdt(g["created_at"]), _pdt(g["expires_at"])
        if created is None or expires is None:
            raise ValueError("bad gtt")
        eng.gtts[g["id"]] = Gtt(
            g["id"],
            g["account_id"],
            g["token"],
            created,
            expires,
            [(Decimal(px), _preq(r)) for px, r in g["legs"]],
            _pd(g["last_ltp"]),
            g["status"],
        )
    eng._exits = {k: _pexits(v) for k, v in d["exits"].items()}
    eng._trails = {k: _Trail(Decimal(b), Decimal(p)) for k, (b, p) in d["trails"].items()}
    eng._client_keys = {(a, c): oid for a, c, oid in d["client_keys"]}
    eng._day_start_equity = {k: Decimal(v) for k, v in d["day_start_equity"].items()}
    eng.mis_leverage = {k: Decimal(v) for k, v in d["mis_leverage"].items()}
    eng.flags = {k: set(v) for k, v in d["flags"].items()}

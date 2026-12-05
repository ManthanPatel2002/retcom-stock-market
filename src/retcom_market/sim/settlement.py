"""Expiry settlement and corporate actions (ARCHITECTURE §5.7, §5.8).

Knowledge: brokers/fno-on-brokers.md (index cash settlement at FSP; stock F&O physical),
07-other-instruments/commodity-derivatives.md (MCX options devolve into futures; physical
futures), currency-derivatives.md (cash at RBI reference rate),
01-history-and-basics/corporate-actions.md.

Mechanics: every expiring position is closed by a *settlement fill* at its settlement value
(intrinsic for options, FSP for futures). Physical delivery then opens a CNC trade at the FSP
(economically equal to taking/giving delivery at the strike: intrinsic + FSP = strike).
MCX options devolve into a futures position at the current futures price (same economics).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from retcom_market.sim.account import Entry
from retcom_market.sim.charges import exercise_charges
from retcom_market.sim.engine import Engine
from retcom_market.sim.types import (
    ZERO,
    Fill,
    Instrument,
    Kind,
    Order,
    OrderStatus,
    OrderType,
    Product,
    Settlement,
    Side,
)


def intrinsic(inst: Instrument, underlying: Decimal) -> Decimal:
    if inst.strike is None or not inst.is_option:
        return ZERO
    if inst.kind is Kind.CE:
        return max(underlying - inst.strike, ZERO)
    return max(inst.strike - underlying, ZERO)


@dataclass(frozen=True)
class SettlementResult:
    account_id: str
    token: str
    qty: int  # signed position that was settled
    price: Decimal  # settlement price used for the closing fill
    action: str  # CASH | PHYSICAL_BUY | PHYSICAL_SELL | SHORT_DELIVERY | DEVOLVE | EXPIRED_OTM
    note: str = ""


def _settle_fill(
    eng: Engine,
    acc_id: str,
    inst: Instrument,
    product: Product,
    qty: int,
    price: Decimal,
    now: datetime,
    tag: str,
    charges: dict[str, Decimal] | None = None,
) -> None:
    """Close ``qty`` (signed position) at ``price`` without exchange charges (settlement)."""
    side = Side.SELL if qty > 0 else Side.BUY
    o = Order(
        eng.next_id("PO"),
        acc_id,
        inst.token,
        side,
        abs(qty),
        OrderType.MARKET,
        product,
        now,
        status=OrderStatus.FILLED,
        filled_qty=abs(qty),
        avg_price=price,
        tag=tag,
        updated_at=now,
    )
    eng.orders[o.id] = o
    f = Fill(
        eng.next_id("PF"),
        o.id,
        acc_id,
        inst.token,
        side,
        abs(qty),
        price,
        now,
        product,
        price,
        charges or {},
        tag,
    )
    eng.accounts[acc_id].apply_fill(inst, f)
    eng._emit(
        "fill",
        now,
        acc_id,
        {
            "id": f.id,
            "order": o.id,
            "token": inst.token,
            "side": side.value,
            "qty": abs(qty),
            "price": str(price),
            "product": product.value,
            "tag": tag,
            "charges": {k: str(v) for k, v in (charges or {}).items()},
        },
    )


def settle_expiry(
    eng: Engine,
    day: date,
    now: datetime,
    final_prices: dict[str, Decimal],
    devolve_futures: dict[str, str] | None = None,
) -> list[SettlementResult]:
    """Settle every derivative position whose expiry is ``day``.

    ``final_prices``: underlying name -> final settlement price (FSP / RBI reference rate / MCX
    settlement). Futures may also be keyed by their token. ``devolve_futures``: MCX option
    token -> futures token it devolves into.
    """
    out: list[SettlementResult] = []
    devolve_futures = devolve_futures or {}
    for acc_id, acc in eng.accounts.items():
        for (tok, prod), p in list(acc.positions.items()):
            inst = eng.instruments[tok]
            if not p.qty or not inst.is_derivative or inst.expiry != day:
                continue
            fsp = final_prices.get(tok) or final_prices.get(inst.underlying)
            if fsp is None:
                raise KeyError(f"no final settlement price for {inst.underlying}")
            # cancel open orders on the expiring contract
            for o in eng.orders.values():
                if o.token == tok and o.account_id == acc_id and not o.status.is_final:
                    o.status = OrderStatus.EXPIRED
                    o.reject_reason = "contract expired"
            qty = p.qty
            if inst.kind is Kind.FUT:
                _settle_fill(eng, acc_id, inst, prod, qty, fsp, now, "EXPIRY_SETTLE")
                res = (
                    _physical(eng, acc_id, inst, qty, fsp, now)
                    if (
                        inst.settlement is Settlement.PHYSICAL
                        and inst.asset_class.value == "equity"
                    )
                    else SettlementResult(acc_id, tok, qty, fsp, "CASH")
                )
                out.append(res)
                continue
            iv = intrinsic(inst, fsp)
            if iv == 0:
                _settle_fill(eng, acc_id, inst, prod, qty, ZERO, now, "EXPIRED_OTM")
                out.append(SettlementResult(acc_id, tok, qty, ZERO, "EXPIRED_OTM"))
                continue
            ch = None
            if qty > 0:
                ch = exercise_charges(
                    eng.rules, inst, qty=qty, intrinsic=iv, day=day, broker=acc.broker
                )
            _settle_fill(
                eng, acc_id, inst, prod, qty, iv, now, "EXERCISE" if qty > 0 else "ASSIGN", ch
            )
            if inst.settlement is Settlement.DEVOLVE:
                fut_tok = devolve_futures.get(tok)
                if fut_tok is None:
                    raise KeyError(f"no devolvement future for {inst.symbol}")
                fut = eng.instruments[fut_tok]
                long_fut = (inst.kind is Kind.CE) == (qty > 0)
                fqty = abs(qty) * (1 if long_fut else -1)
                fpx = final_prices.get(fut_tok) or fsp
                _settle_fill(eng, acc_id, fut, Product.NRML, -fqty, fpx, now, "DEVOLVE")
                out.append(SettlementResult(acc_id, tok, qty, iv, "DEVOLVE", f"into {fut.symbol}"))
            elif inst.settlement is Settlement.PHYSICAL:
                long_stock = (inst.kind is Kind.CE) == (qty > 0)
                out.append(
                    _physical(eng, acc_id, inst, abs(qty) if long_stock else -abs(qty), fsp, now)
                )
            else:
                out.append(SettlementResult(acc_id, tok, qty, iv, "CASH"))
        eng.refresh_margin(acc, now)
    for r in out:
        eng._emit(
            "settlement",
            now,
            r.account_id,
            {
                "token": r.token,
                "qty": r.qty,
                "price": str(r.price),
                "action": r.action,
                "note": r.note,
            },
        )
    return out


def _physical(
    eng: Engine, acc_id: str, deriv: Instrument, stock_qty: int, fsp: Decimal, now: datetime
) -> SettlementResult:
    """Delivery leg: +qty = take delivery (CNC buy), -qty = give delivery (CNC sell)."""
    acc = eng.accounts[acc_id]
    stock_tok = deriv.underlying_token
    if stock_tok is None or stock_tok not in eng.instruments:
        raise KeyError(f"no cash instrument for {deriv.underlying}")
    stock = eng.instruments[stock_tok]
    if stock_qty > 0:
        _settle_fill(eng, acc_id, stock, Product.CNC, -stock_qty, fsp, now, "DELIVERY_IN")
        return SettlementResult(acc_id, deriv.token, stock_qty, fsp, "PHYSICAL_BUY")
    h = acc.holdings.get(stock_tok)
    have = h.qty if h else 0
    give = min(have, -stock_qty)
    if give > 0:
        _settle_fill(eng, acc_id, stock, Product.CNC, give, fsp, now, "DELIVERY_OUT")
    short = -stock_qty - give
    if short > 0:
        # Short delivery: exchange auction close-out. Paper: debit the value at FSP + 20% penalty
        # estimate [Uncertain - auction price/penalty vary], flagged for review.
        penalty = fsp * short * stock.multiplier * Decimal("0.20")
        acc.post(
            now, Entry.SETTLEMENT, -penalty, deriv.token, f"short delivery {short} {stock.symbol}"
        )
        return SettlementResult(
            acc_id,
            deriv.token,
            stock_qty,
            fsp,
            "SHORT_DELIVERY",
            f"short {short} shares; penalty estimate debited",
        )
    return SettlementResult(acc_id, deriv.token, stock_qty, fsp, "PHYSICAL_SELL")


def force_close_before_tender(eng: Engine, day: date, now: datetime, days_before: int = 3) -> int:
    """MCX physical-delivery futures cannot be delivered in paper: close them ``days_before``
    calendar days before expiry (tender period) at the last price."""
    n = 0
    for acc_id, acc in eng.accounts.items():
        for (tok, prod), p in list(acc.positions.items()):
            inst = eng.instruments[tok]
            if (
                p.qty
                and inst.kind is Kind.FUT
                and inst.settlement is Settlement.PHYSICAL
                and inst.asset_class.value == "commodity"
                and inst.expiry is not None
                and (inst.expiry - day).days <= days_before
            ):
                px = eng.ltp(tok)
                if px is None:
                    continue
                _settle_fill(eng, acc_id, inst, prod, p.qty, px, now, "AUTO_TENDER_CLOSE")
                n += 1
    return n


# --------------------------------------------------------------------------- corporate actions
class CAType(StrEnum):
    SPLIT = "split"  # ratio = new shares per old share (e.g. 5 for 10->2 face value)
    BONUS = "bonus"  # ratio = bonus shares per held share (e.g. 1 for 1:1)
    DIVIDEND = "dividend"  # amount per share (INR)


@dataclass(frozen=True)
class CorporateAction:
    token: str
    kind: CAType
    ex_date: date
    ratio: Decimal = Decimal(1)
    amount: Decimal = ZERO


def apply_corporate_action(eng: Engine, ca: CorporateAction, now: datetime) -> int:
    """Adjust CNC holdings for split/bonus (qty up, avg down; total cost unchanged) and credit
    dividends. Returns the number of accounts affected."""
    if ca.ratio <= 0 or ca.amount < 0:
        raise ValueError("invalid corporate action")
    n = 0
    for acc in eng.accounts.values():
        h = acc.holdings.get(ca.token)
        if h is None or h.qty <= 0:
            continue
        n += 1
        if ca.kind is CAType.DIVIDEND:
            acc.post(now, Entry.DIVIDEND, ca.amount * h.qty, ca.token, f"dividend {ca.amount}/sh")
            continue
        factor = ca.ratio if ca.kind is CAType.SPLIT else (1 + ca.ratio)
        new_qty = int(h.qty * factor)  # fractional entitlements are paid in cash by the company
        cost = h.avg_price * h.qty
        h.qty = new_qty
        h.t1_qty = int(h.t1_qty * factor)
        h.avg_price = cost / new_qty if new_qty else ZERO
        eng._emit(
            "ledger",
            now,
            acc.id,
            {
                "kind": "CORP_ACTION",
                "token": ca.token,
                "type": ca.kind.value,
                "ratio": str(ca.ratio),
            },
        )
    return n

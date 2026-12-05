"""Angel One instrument master (OpenAPIScripMaster.json) -> ``sim.types.Instrument``.

Scaling [Verify in Phase 1 live check; SMARTAPI-NOTES §3]: ``tick_size`` and option ``strike`` are
in paise (/100) for every segment; CDS strikes may use another scale (``STRIKE_SCALE``).
Settlement: index derivatives cash; stock derivatives physical; MCX options devolve into futures;
MCX futures physical except the cash-settled list; currency cash.
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from retcom_market.sim.types import Exchange, Instrument, Kind, Settlement

EXCH_SEG = {
    "nse_cm": Exchange.NSE,
    "bse_cm": Exchange.BSE,
    "nse_fo": Exchange.NFO,
    "bse_fo": Exchange.BFO,
    "mcx_fo": Exchange.MCX,
    "cde_fo": Exchange.CDS,
    "nse": Exchange.NSE,
    "bse": Exchange.BSE,
    "nfo": Exchange.NFO,
    "bfo": Exchange.BFO,
    "mcx": Exchange.MCX,
    "cds": Exchange.CDS,
}
# WebSocket exchangeType codes (SMARTAPI-NOTES §4).
WS_EXCHANGE_TYPE = {
    Exchange.NSE: 1,
    Exchange.NFO: 2,
    Exchange.BSE: 3,
    Exchange.BFO: 4,
    Exchange.MCX: 5,
    Exchange.CDS: 13,
}
STRIKE_SCALE = {Exchange.CDS: Decimal(100)}  # default 100 for all segments [Verify]
TICK_SCALE = Decimal(100)
FUT_TYPES = {"FUTIDX", "FUTSTK", "FUTCOM", "FUTCUR", "FUTIRC", "FUTENR", "FUTBAS", "FUTBLN"}
OPT_TYPES = {"OPTIDX", "OPTSTK", "OPTFUT", "OPTCUR", "OPTIRC", "OPTCOM", "OPTBLN"}
INDEX_TYPES = {"OPTIDX", "FUTIDX"}
# MCX futures settled in cash (energy and index); the rest are treated as physical (force-closed
# before tender in paper). [Changes often — check MCX contract specs]
MCX_CASH = {"CRUDEOIL", "CRUDEOILM", "NATURALGAS", "NATGASMINI", "MCXBULLDEX", "MCXMETLDEX"}
# Derivative underlying name -> Angel index row name (AMXIDX "name" field). [Verify]
INDEX_ALIASES = {
    "NIFTY": ("NIFTY", "Nifty 50"),
    "BANKNIFTY": ("BANKNIFTY", "Nifty Bank"),
    "FINNIFTY": ("FINNIFTY", "Nifty Fin Service"),
    "MIDCPNIFTY": ("MIDCPNIFTY", "NIFTY MID SELECT"),
    "NIFTYNXT50": ("NIFTYNXT50", "Nifty Next 50"),
    "SENSEX": ("SENSEX",),
    "BANKEX": ("BANKEX",),
    "SENSEX50": ("SENSEX50", "SNSX50"),
}
_EXP = re.compile(r"^\d{2}[A-Z]{3}\d{4}$")


class MasterRowError(ValueError):
    pass


@dataclass(frozen=True)
class MasterRow:
    token: str
    symbol: str
    name: str
    expiry: date | None
    strike: Decimal | None
    lot: int
    itype: str
    exchange: Exchange
    tick: Decimal


def _dec(v: Any) -> Decimal:
    try:
        return Decimal(str(v))
    except (InvalidOperation, ValueError) as e:
        raise MasterRowError("bad number") from e


def parse_row(raw: dict[str, Any]) -> MasterRow | None:
    """Validate one master row. Returns None for segments/types we don't trade."""
    seg = str(raw.get("exch_seg", "")).lower()
    exch = EXCH_SEG.get(seg)
    if exch is None:
        return None
    token = str(raw.get("token", "")).strip()
    symbol = str(raw.get("symbol", "")).strip()
    if not token.isdigit() or not symbol or len(symbol) > 64:
        raise MasterRowError("bad token/symbol")
    itype = str(raw.get("instrumenttype", "")).strip().upper()
    exp_s = str(raw.get("expiry", "")).strip().upper()
    expiry = None
    if exp_s:
        if not _EXP.match(exp_s):
            raise MasterRowError("bad expiry")
        expiry = datetime.strptime(exp_s, "%d%b%Y").date()
    strike_raw = _dec(raw.get("strike", "-1"))
    strike = None
    if strike_raw > 0:
        strike = strike_raw / STRIKE_SCALE.get(exch, Decimal(100))
    lot = int(_dec(raw.get("lotsize", "1")))
    tick = max(_dec(raw.get("tick_size", "0")), Decimal(0)) / TICK_SCALE  # indices: -1
    if lot <= 0 or lot > 1_000_000:
        raise MasterRowError("bad lot/tick")
    return MasterRow(
        token, symbol, str(raw.get("name", "")).strip(), expiry, strike, lot, itype, exch, tick
    )


def to_instrument(r: MasterRow) -> Instrument | None:
    if r.itype == "AMXIDX":
        kind = Kind.IDX
    elif r.itype in FUT_TYPES:
        kind = Kind.FUT
    elif r.itype in OPT_TYPES:
        if r.symbol.endswith("CE"):
            kind = Kind.CE
        elif r.symbol.endswith("PE"):
            kind = Kind.PE
        else:
            return None
        if r.strike is None:
            return None
    elif r.itype == "" and r.exchange in (Exchange.NSE, Exchange.BSE):
        if r.exchange is Exchange.NSE and not r.symbol.endswith(("-EQ", "-BE", "-BZ", "-SM")):
            return None
        kind = Kind.EQ
    else:
        return None
    if kind in (Kind.FUT, Kind.CE, Kind.PE) and r.expiry is None:
        return None
    is_index = r.itype in INDEX_TYPES
    if kind is Kind.EQ or kind is Kind.IDX:
        settlement = Settlement.NONE
    elif r.exchange is Exchange.CDS or is_index:
        settlement = Settlement.CASH
    elif r.exchange is Exchange.MCX:
        if kind is Kind.FUT:
            settlement = Settlement.CASH if r.name in MCX_CASH else Settlement.PHYSICAL
        else:
            settlement = Settlement.DEVOLVE
    else:
        settlement = Settlement.PHYSICAL
    underlying = r.name or r.symbol.split("-")[0]
    return Instrument(
        token=r.token,
        exchange=r.exchange,
        kind=kind,
        symbol=r.symbol,
        underlying=underlying,
        lot_size=r.lot if kind not in (Kind.EQ, Kind.IDX) else 1,
        tick_size=r.tick if r.tick > 0 else Decimal("0.05"),
        expiry=r.expiry,
        strike=r.strike,
        settlement=settlement,
        is_index_underlying=is_index,
        name=r.name,
    )


@dataclass
class MasterLoad:
    instruments: list[Instrument]
    rejected: int
    skipped: int


def build_universe(raw_rows: list[dict[str, Any]], today: date | None = None) -> MasterLoad:
    """Parse all rows, drop expired contracts, and link derivatives to their underlying token
    (cash stock, index, or the MCX future an option devolves into)."""
    insts: list[Instrument] = []
    rejected = skipped = 0
    for raw in raw_rows:
        if not isinstance(raw, dict):
            rejected += 1
            continue
        try:
            row = parse_row(raw)
        except MasterRowError:
            rejected += 1
            continue
        if row is None:
            skipped += 1
            continue
        inst = to_instrument(row)
        if inst is None or (today and inst.expiry and inst.expiry < today):
            skipped += 1
            continue
        insts.append(inst)
    nse_eq = {
        i.underlying: i.token for i in insts if i.kind is Kind.EQ and i.exchange is Exchange.NSE
    }
    bse_eq = {
        i.underlying: i.token for i in insts if i.kind is Kind.EQ and i.exchange is Exchange.BSE
    }
    idx_by_name: dict[str, str] = {}
    for i in insts:
        if i.kind is Kind.IDX:
            idx_by_name.setdefault(i.name.upper(), i.token)
            idx_by_name.setdefault(i.symbol.upper(), i.token)
    mcx_futs: dict[str, list[Instrument]] = defaultdict(list)
    for i in insts:
        if i.exchange is Exchange.MCX and i.kind is Kind.FUT:
            mcx_futs[i.underlying].append(i)
    for lst in mcx_futs.values():
        lst.sort(key=lambda x: x.expiry or date.max)
    linked: list[Instrument] = []
    for i in insts:
        und_tok: str | None = None
        if i.is_derivative:
            if i.is_index_underlying:
                for alias in INDEX_ALIASES.get(i.underlying, (i.underlying,)):
                    und_tok = idx_by_name.get(alias.upper())
                    if und_tok:
                        break
            elif i.exchange is Exchange.NFO:
                und_tok = nse_eq.get(i.underlying)
            elif i.exchange is Exchange.BFO:
                und_tok = bse_eq.get(i.underlying) or nse_eq.get(i.underlying)
            elif i.exchange is Exchange.MCX and i.is_option:
                futs = [
                    f
                    for f in mcx_futs.get(i.underlying, [])
                    if f.expiry and i.expiry and f.expiry >= i.expiry
                ]
                und_tok = futs[0].token if futs else None
        linked.append(replace(i, underlying_token=und_tok) if und_tok else i)
    return MasterLoad(linked, rejected, skipped)

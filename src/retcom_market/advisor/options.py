"""Option-chain analytics.

Knowledge: 14-derivatives/oi-and-option-chain-analysis.md, implied-volatility.md.

Pure functions on a validated chain. Mid prices, never LTP, for decisions. Defined-risk structures
only (options-playbook.md: retail defaults are defined-risk).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

ZERO = Decimal(0)


@dataclass(frozen=True)
class Quote:
    bid: Decimal
    ask: Decimal
    oi: int  # contracts (units / lot? -> we store lots)
    oi_change: int
    volume: int  # lots
    iv: Decimal | None  # %

    @property
    def mid(self) -> Decimal | None:
        if self.bid <= 0 or self.ask <= 0 or self.ask < self.bid:
            return None
        return (self.bid + self.ask) / 2

    def spread_pct(self) -> Decimal | None:
        m = self.mid
        return (self.ask - self.bid) / m * 100 if m else None


@dataclass(frozen=True)
class Strike:
    strike: Decimal
    call: Quote
    put: Quote


@dataclass(frozen=True)
class Chain:
    underlying: str
    spot: Decimal
    lot_size: int
    strikes: tuple[Strike, ...]
    is_index: bool = True

    def __post_init__(self) -> None:
        if self.spot <= 0 or self.lot_size < 1:
            raise ValueError("spot must be > 0 and lot_size >= 1")
        ks = [s.strike for s in self.strikes]
        if ks != sorted(ks) or len(set(ks)) != len(ks):
            raise ValueError("strikes must be unique and ascending")


def pcr_oi(chain: Chain, band_pct: Decimal | None = None) -> Decimal | None:
    rows = chain.strikes
    if band_pct is not None:
        lo, hi = chain.spot * (1 - band_pct / 100), chain.spot * (1 + band_pct / 100)
        rows = tuple(s for s in rows if lo <= s.strike <= hi)
    calls = sum(s.call.oi for s in rows)
    puts = sum(s.put.oi for s in rows)
    return Decimal(puts) / calls if calls else None


def pcr_change_oi(chain: Chain) -> Decimal | None:
    c = sum(s.call.oi_change for s in chain.strikes)
    p = sum(s.put.oi_change for s in chain.strikes)
    return Decimal(p) / c if c else None


def max_pain(chain: Chain) -> Decimal | None:
    """Strike where total intrinsic value paid to option holders is smallest."""
    if not chain.strikes:
        return None
    best: tuple[Decimal, Decimal] | None = None
    for settle in (s.strike for s in chain.strikes):
        pain = sum(
            (
                max(settle - s.strike, ZERO) * s.call.oi + max(s.strike - settle, ZERO) * s.put.oi
                for s in chain.strikes
            ),
            ZERO,
        )
        if best is None or pain < best[0]:
            best = (pain, settle)
    return best[1] if best else None


def oi_walls(chain: Chain, top: int = 3) -> dict[str, list[Decimal]]:
    calls = sorted(chain.strikes, key=lambda s: s.call.oi, reverse=True)[:top]
    puts = sorted(chain.strikes, key=lambda s: s.put.oi, reverse=True)[:top]
    return {
        "call_oi_resistance": [s.strike for s in calls],
        "put_oi_support": [s.strike for s in puts],
    }


def iv_rank(history: Sequence[Decimal], now: Decimal) -> tuple[Decimal | None, Decimal | None]:
    """(IV rank, IV percentile) over the given history (use ~252 sessions)."""
    if len(history) < 20:
        return None, None
    lo, hi = min(history), max(history)
    rank = (now - lo) / (hi - lo) * 100 if hi > lo else None
    pct = Decimal(sum(1 for v in history if v < now)) / len(history) * 100
    return rank, pct


def is_liquid(q: Quote, *, is_index: bool) -> bool:
    """Liquidity filter (oi-and-option-chain-analysis.md#8).

    spread <= 2% (index) / 5% (stock), OI >= 50 lots, volume >= 100 lots.
    """
    sp = q.spread_pct()
    if sp is None:
        return False
    return sp <= (Decimal(2) if is_index else Decimal(5)) and q.oi >= 50 and q.volume >= 100


def atm_strike(chain: Chain) -> Strike | None:
    if not chain.strikes:
        return None
    return min(chain.strikes, key=lambda s: abs(s.strike - chain.spot))


@dataclass(frozen=True)
class Structure:
    kind: Literal["long_call", "long_put", "bull_call_spread", "bear_put_spread"]
    legs: tuple[tuple[Literal["buy", "sell"], Literal["CE", "PE"], Decimal, Decimal], ...]
    net_debit: Decimal  # per unit (= max loss per unit)
    max_profit: Decimal | None  # per unit; None = unlimited (long option)
    breakeven: Decimal


def debit_spread(
    chain: Chain, direction: Literal["bull", "bear"], width_steps: int = 2
) -> Structure | None:
    """ATM debit spread with liquid legs; None if any leg fails the liquidity filter."""
    atm = atm_strike(chain)
    if atm is None:
        return None
    i = chain.strikes.index(atm)
    j = i + width_steps if direction == "bull" else i - width_steps
    if not 0 <= j < len(chain.strikes):
        return None
    far = chain.strikes[j]
    if direction == "bull":
        a, b = atm.call, far.call
        typ: Literal["CE", "PE"] = "CE"
    else:
        a, b = atm.put, far.put
        typ = "PE"
    if not (is_liquid(a, is_index=chain.is_index) and is_liquid(b, is_index=chain.is_index)):
        return None
    # Conservative fills: pay the ask on the long leg, receive the bid on the short leg.
    debit = a.ask - b.bid
    width = abs(far.strike - atm.strike)
    if debit <= 0 or debit >= width:
        return None
    be = atm.strike + debit if direction == "bull" else atm.strike - debit
    return Structure(
        "bull_call_spread" if direction == "bull" else "bear_put_spread",
        (("buy", typ, atm.strike, a.ask), ("sell", typ, far.strike, b.bid)),
        debit,
        width - debit,
        be,
    )


def summary(chain: Chain) -> dict[str, str | list[str] | None]:
    mp = max_pain(chain)
    walls = oi_walls(chain)

    def s(x: Decimal | None) -> str | None:
        return None if x is None else str(x.quantize(Decimal("0.01")))

    return {
        "spot": str(chain.spot),
        "pcr_oi": s(pcr_oi(chain)),
        "pcr_oi_atm_5pct": s(pcr_oi(chain, Decimal(5))),
        "pcr_change_oi": s(pcr_change_oi(chain)),
        "max_pain": s(mp),
        "max_pain_distance_pct": s(abs(chain.spot - mp) / chain.spot * 100) if mp else None,
        "call_oi_resistance": [str(x) for x in walls["call_oi_resistance"]],
        "put_oi_support": [str(x) for x in walls["put_oi_support"]],
    }

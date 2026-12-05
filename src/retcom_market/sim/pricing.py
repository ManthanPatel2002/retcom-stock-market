"""Option pricing analytics: Black-76 (futures/forward) and Black-Scholes (spot) with Greeks
and implied volatility. Formulas: knowledge/14-derivatives/option-pricing-models.md and
option-greeks-in-depth.md.

These are *analytics* (IV, Greeks, margin scenarios, synthetic research prices) and use float.
Execution prices never come from here; money values crossing back into the ledger are converted
with ``to_dec`` at the boundary.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import Decimal

SQRT2 = math.sqrt(2.0)


def ncdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / SQRT2))


def npdf(x: float) -> float:
    return math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)


def to_dec(x: float, places: str = "0.0001") -> Decimal:
    return Decimal(repr(x)).quantize(Decimal(places))


@dataclass(frozen=True)
class Greeks:
    price: float
    delta: float
    gamma: float
    theta: float  # per calendar day
    vega: float  # per 1 vol point (0.01)
    iv: float


def black76(f: float, k: float, t: float, sigma: float, r: float, is_call: bool) -> float:
    """Price of a European option on a forward ``f`` (discounted at ``r``)."""
    if f <= 0 or k <= 0:
        raise ValueError("forward and strike must be > 0")
    if t <= 0 or sigma <= 0:
        intrinsic = max(f - k, 0.0) if is_call else max(k - f, 0.0)
        return intrinsic * math.exp(-r * max(t, 0.0))
    st = sigma * math.sqrt(t)
    d1 = (math.log(f / k) + 0.5 * sigma * sigma * t) / st
    d2 = d1 - st
    df = math.exp(-r * t)
    if is_call:
        return df * (f * ncdf(d1) - k * ncdf(d2))
    return df * (k * ncdf(-d2) - f * ncdf(-d1))


def bs_spot(
    s: float, k: float, t: float, sigma: float, r: float, is_call: bool, q: float = 0.0
) -> float:
    """Black-Scholes on spot with dividend yield ``q`` (= Black-76 on the implied forward)."""
    f = s * math.exp((r - q) * max(t, 0.0))
    return black76(f, k, t, sigma, r, is_call)


def greeks76(f: float, k: float, t: float, sigma: float, r: float, is_call: bool) -> Greeks:
    price = black76(f, k, t, sigma, r, is_call)
    if t <= 0 or sigma <= 0:
        itm = (f > k) if is_call else (f < k)
        delta = (1.0 if is_call else -1.0) if itm else 0.0
        return Greeks(price, delta, 0.0, 0.0, 0.0, sigma)
    st = sigma * math.sqrt(t)
    d1 = (math.log(f / k) + 0.5 * sigma * sigma * t) / st
    df = math.exp(-r * t)
    delta = df * ncdf(d1) if is_call else -df * ncdf(-d1)
    gamma = df * npdf(d1) / (f * st)
    vega = df * f * npdf(d1) * math.sqrt(t) / 100.0
    # Black-76 theta (per year): time decay of the forward option plus discounting.
    theta_y = -df * f * npdf(d1) * sigma / (2.0 * math.sqrt(t)) + r * price
    return Greeks(price, delta, gamma, theta_y / 365.0, vega, sigma)


def implied_vol(
    price: float,
    f: float,
    k: float,
    t: float,
    r: float,
    is_call: bool,
    lo: float = 1e-4,
    hi: float = 5.0,
    tol: float = 1e-6,
    max_iter: int = 200,
) -> float | None:
    """Bisection IV. None when the price is outside no-arbitrage bounds or inputs are invalid."""
    if price <= 0 or f <= 0 or k <= 0 or t <= 0:
        return None
    df = math.exp(-r * t)
    intrinsic = df * (max(f - k, 0.0) if is_call else max(k - f, 0.0))
    upper = df * (f if is_call else k)
    if price < intrinsic - 1e-9 or price >= upper:
        return None
    a, b = lo, hi
    if black76(f, k, t, b, r, is_call) < price:
        return None
    for _ in range(max_iter):
        m = 0.5 * (a + b)
        if black76(f, k, t, m, r, is_call) < price:
            a = m
        else:
            b = m
        if b - a < tol:
            break
    return 0.5 * (a + b)

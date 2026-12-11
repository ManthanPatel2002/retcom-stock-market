---
id: ai.options-analytics.pricing-greeks-and-volatility-surface
title: Option Pricing Engines, Greeks Computation, Implied Volatility Solving, Volatility Surface Modelling and ML for Options
domain: quantitative-finance
subdomain: options-analytics
topics: [option-pricing, black-scholes, binomial-trees, monte-carlo-pricing, greeks, implied-volatility, volatility-surface, skew, term-structure, quantlib, ml-for-options]
markets: [IN]
asset_classes: [options, index]
tech_stack: [numpy, scipy, quantlib, arch]
doc_type: how-to
sources: [paper-black-scholes-1973, paper-crr-1979, book-hull, lib-quantlib, lib-scipy, lib-arch]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-06-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [option-trader, coding-agents]
related: [options-strategy-backtesting-and-risk.md, ../quant-finance/volatility-forecasting.md, ../../14-derivatives/option-pricing-models.md, ../../14-derivatives/option-greeks-in-depth.md, ../../14-derivatives/implied-volatility.md]
tags: [bsm, black-76, european, american, crr, iv-solver, brent, newton, vega, surface, smile, sticky-strike, interpolation, arbitrage-free, iv-forecast]
---

# Option Pricing, Greeks, IV and Volatility Surfaces (engineering view)

## Summary
The finance of option pricing, Greeks and IV is already in `../../14-derivatives/option-pricing-models.md`,
`option-greeks-in-depth.md` and `implied-volatility.md` (BSM, CRR, parity, IV rank, skew, term structure, India VIX).
Retcom code has `sim/pricing.py`, `sim/payoff.py` and `advisor/options.py`. This doc covers the **engineering** of
these computations — which engine for which contract, numerically robust IV solving, building a volatility surface
from a noisy Indian option chain, and where ML helps (or does not).

## Which pricing engine (Indian contracts)
| Contract | Exercise / settlement | Engine |
|---|---|---|
| NSE index options (NIFTY, BANKNIFTY, …) | European, cash-settled | Black–Scholes on spot with dividend yield, or **Black-76 on the future/forward** (avoids dividend estimation) |
| NSE stock options | European, **physically settled** (since 2018-era rules; check current F&O rules) | BSM/Black-76; settlement affects margin and expiry handling, not the model |
| US equity options | American | Binomial CRR (`paper-crr-1979`) or QuantLib American engines |
| Path-dependent/exotic | — | Monte Carlo (not needed for current scope) |
**QuantLib** (1.44, BSD-style licence) provides tested engines, calendars (incl. India) and day counts; a small NumPy
implementation (as in `sim/pricing.py`) is fine for European options if tested against QuantLib values.

## Implied volatility solving (robust)
- Check **no-arbitrage bounds** first (intrinsic ≤ price ≤ forward/discounted spot); outside → no IV (data error or stale quote).
- Use **Brent's method** on [1e-4, 5.0] (bracketing, always converges) or Newton with vega and a Brent fallback;
  deep ITM/OTM options with tiny vega are ill-conditioned → prefer OTM options for the surface (puts below forward,
  calls above).
- Use **mid prices** with a spread filter; skip quotes with zero bid, stale last-trade time, or tiny OI/volume.
- Time to expiry in **years from timestamps** (expiry at 15:30 IST), not calendar days rounded; on expiry day this matters a lot.

```python
import math
from scipy.optimize import brentq
from scipy.stats import norm


def black76_call(f: float, k: float, t: float, r: float, vol: float) -> float:
    d1 = (math.log(f / k) + 0.5 * vol * vol * t) / (vol * math.sqrt(t))
    d2 = d1 - vol * math.sqrt(t)
    return math.exp(-r * t) * (f * norm.cdf(d1) - k * norm.cdf(d2))


def implied_vol_call(price: float, f: float, k: float, t: float, r: float) -> float | None:
    """Analytics only (floats acceptable for vol); money values elsewhere stay Decimal."""
    disc = math.exp(-r * t)
    lo, hi = disc * max(f - k, 0.0), disc * f
    if t <= 0 or not (lo < price < hi):
        return None
    return brentq(lambda v: black76_call(f, k, t, r, v) - price, 1e-4, 5.0, xtol=1e-8)
```

## Greeks computation
Closed-form BSM/Black-76 Greeks for European options; finite differences (bump-and-reprice) for American/numerical
engines; **portfolio Greeks** = Σ qty × lot × Greek (lot sizes from the dated rules table). Report vega per 1 vol
point and theta per calendar day (state the convention).

## Volatility surface
1. Per expiry: compute OTM IVs vs log-moneyness `ln(K/F)`; filter outliers.
2. Fit a smooth smile per expiry: low-order polynomial in moneyness, cubic spline, or a parametric form (SVI-family
   is widely used in industry — verify the source paper before implementing; not in the registry yet).
3. Interpolate across expiries in **total variance** `w = σ²·t` (should increase with t — calendar no-arbitrage).
4. Check butterfly/calendar arbitrage; flag, do not silently fix.
5. Store the fitted surface with `snapshot_id`; features: ATM IV, 25-delta risk reversal (skew), term slope, IV rank.

## ML for options (where it helps) **[Strategy]**
| Use | Approach | Caution |
|---|---|---|
| Forecast realised vol (to compare with IV) | HAR-RV, GARCH (`arch`), GBM on vol features (`../quant-finance/volatility-forecasting.md`) | Benchmark against HAR; evaluate with QLIKE |
| Predict IV changes around events | Event features + GBM | Small samples per event type |
| Strike/structure ranking | Rules first (premium, liquidity, max loss) | ML only after rule baseline has paper evidence |
| Neural pricing/surface fitting | Research only | Arbitrage violations; no need at our scale |

## Failure modes
IV from stale/illiquid quotes; wrong time to expiry on expiry day; using spot BSM with unknown dividends instead of
the future; surfaces with arbitrage; floats in money calculations (keep P&L/premium cash in Decimal).

## References
`paper-black-scholes-1973`, `paper-crr-1979`, `book-hull`, QuantLib (`lib-quantlib`), SciPy (`lib-scipy`), arch (`lib-arch`).

## Related
[Options strategy backtesting & risk](options-strategy-backtesting-and-risk.md) · [Volatility forecasting](../quant-finance/volatility-forecasting.md) · [Option pricing models](../../14-derivatives/option-pricing-models.md) ·
[Greeks in depth](../../14-derivatives/option-greeks-in-depth.md) · [Implied volatility](../../14-derivatives/implied-volatility.md)

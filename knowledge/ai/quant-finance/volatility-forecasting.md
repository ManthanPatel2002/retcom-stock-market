---
id: ai.quant-finance.volatility-forecasting
title: Volatility Forecasting in Practice — Realised Measures, EWMA, HAR-RV, GARCH, Implied Volatility and ML
domain: quantitative-finance
subdomain: quant-finance
topics: [volatility-forecasting, realized-volatility, har-rv, ewma, garch, implied-volatility, range-estimators, india-vix, position-sizing]
markets: [IN, global]
asset_classes: [index, equity, options]
tech_stack: [numpy, polars, arch, lightgbm]
doc_type: how-to
sources: [paper-corsi-2009, paper-bollerslev-1986, paper-gjr-1993, book-tsay, lib-arch]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2028-06-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [option-trader, risk-manager, technical-trader, coding-agents]
related: [../time-series/garch-family.md, forecasting-targets-horizons-uncertainty.md, ../options-analytics/pricing-greeks-and-volatility-surface.md, ../../14-derivatives/implied-volatility.md, ../../05-technical-analysis/indicators-volatility-volume.md]
tags: [rv, parkinson, garman-klass, yang-zhang, har, ewma-0.94, vrp, qlike, vix, atr]
---

# Volatility Forecasting in Practice

## Summary
Volatility is the most forecastable quantity in markets and the one Retcom uses most: **position size, stop distance,
VaR, regime and every options decision** depend on it. Use a ladder of models — **EWMA → HAR-RV → GARCH/GJR → implied
volatility blend → ML** — and keep a model only if it beats the simpler one out of sample on QLIKE.

## Measuring volatility (the target)
| Estimator | Data | Formula idea | Note |
|---|---|---|---|
| Close-to-close | Daily closes | std of log returns | Noisy; ignores intraday range. |
| **Parkinson** | High, low | `(ln H/L)² / (4 ln 2)` | ~5× more efficient; biased by gaps. |
| **Garman–Klass** | OHLC | uses open, high, low, close | Ignores overnight gaps. |
| **Yang–Zhang** | OHLC + previous close | combines overnight, open-close, Rogers–Satchell | Handles gaps — good default for NSE daily bars **[Strategy]**. |
| **Realised variance** | Intraday returns (e.g. 5-min) | Σ r²_intraday (+ overnight term) | Best proxy; needs clean intraday data; microstructure noise at very high frequency. |
| ATR | High/low/close | Wilder smoothing of true range | Already used by the scanner (`../../05-technical-analysis/indicators-volatility-volume.md`). |
| Implied vol (IV) / India VIX | Option prices | Market's forward-looking estimate (risk-neutral) | Contains a variance risk premium (usually IV > realised). |

## Forecasting models
1. **EWMA** `σ²_t = λσ²_{t−1} + (1−λ) r²_{t−1}`, λ ≈ 0.94 daily (RiskMetrics convention). No fitting; robust baseline.
2. **HAR-RV** (`paper-corsi-2009`): `RV_{t+1} = β₀ + β_d RV_t + β_w RV_t^{(5)} + β_m RV_t^{(22)} + ε` (daily, weekly,
   monthly averages; often in logs). Simple OLS, captures long memory, strong at 1–22 day horizons.
3. **GARCH family** (`../time-series/garch-family.md`): conditional variance from returns only; GJR for leverage.
4. **IV blend:** regress future realised vol on IV and HAR forecasts — IV often adds information (especially before
   scheduled events) **[Opinion — test on NSE data]**.
5. **ML (GBDT) on HAR features + event/calendar flags** (results date, expiry, RBI policy, budget, election) — useful
   because jumps are event-driven; must beat HAR on QLIKE.

## Python: HAR-RV fitted on training data
```python
import numpy as np
import numpy.typing as npt
import statsmodels.api as sm


def har_design(
    rv: npt.NDArray[np.float64],
) -> tuple[npt.NDArray[np.float64], npt.NDArray[np.float64]]:
    """X_t = [1, log RV_t, log mean RV_{t-4..t}, log mean RV_{t-21..t}], y_t = log RV_{t+1}."""
    lrv = np.log(np.maximum(rv, 1e-12))
    n = rv.size
    rows, ys = [], []
    for t in range(21, n - 1):
        rows.append(
            [1.0, lrv[t], np.log(rv[t - 4 : t + 1].mean()), np.log(rv[t - 21 : t + 1].mean())]
        )
        ys.append(lrv[t + 1])
    return np.asarray(rows), np.asarray(ys)


def fit_har(rv_train: npt.NDArray[np.float64]) -> npt.NDArray[np.float64]:
    X, y = har_design(rv_train)
    return sm.OLS(y, X).fit().params  # forecast: exp(x_t @ params) * bias_correction
```
Log models forecast the median; multiply by `exp(0.5 σ²_resid)` for the mean under log-normal errors.

## Using forecasts in Retcom
- **Sizing:** `qty = risk_inr / (stop_distance)`, with stop distance ≥ k × forecast daily σ × price (k from the
  playbook) — compute money values in `Decimal`.
- **Options (option-trader):** compare 5-day/expiry-horizon forecast σ with ATM IV of that expiry →
  VRP = IV − forecast. Large positive VRP + no scheduled event → defined-risk premium-selling candidates; event ahead →
  expect IV crush after the event (`../../14-derivatives/implied-volatility.md` §8).
- **Regime:** forecast σ percentile vs 1-year history feeds the high-vol regime flag.
- **Risk-manager:** portfolio VaR/ES with forecast σ and correlations (stress with 2020-03 correlations).

## Evaluation
QLIKE and MSE on log variance vs realised proxy; Mincer–Zarnowitz regression (realised on forecast: intercept 0, slope 1);
DM tests between models; performance in high-vol periods separately (models differ most there); VaR hit rates.

## Failure modes
Evaluating with a noisy proxy and MSE (penalises the wrong model — QLIKE is robust); ignoring overnight gaps (NSE
gap risk is large around results and global events); using IV as "expected move" without accounting for VRP; fitting
through holidays/half-sessions incorrectly; annualisation constant mismatch (248 vs 252).

## References
`paper-corsi-2009`, `paper-bollerslev-1986`, `paper-gjr-1993`, `book-tsay`, `arch` docs.

## Related
[GARCH family](../time-series/garch-family.md) · [Forecast targets & uncertainty](forecasting-targets-horizons-uncertainty.md) ·
[Vol surface](../options-analytics/pricing-greeks-and-volatility-surface.md) · [Implied volatility](../../14-derivatives/implied-volatility.md) · [Volatility indicators](../../05-technical-analysis/indicators-volatility-volume.md)

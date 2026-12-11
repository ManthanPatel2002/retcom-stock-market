---
id: ai.time-series.var-vecm-cointegration
title: VAR, VECM and Cointegration (pairs and statistical arbitrage foundations)
domain: quantitative-finance
subdomain: time-series
topics: [var, vecm, cointegration, engle-granger, johansen, granger-causality, impulse-response, pairs-trading, statistical-arbitrage]
markets: [IN, global]
asset_classes: [equity, index, futures, commodity, currency]
tech_stack: [statsmodels, numpy]
doc_type: how-to
sources: [paper-engle-granger-1987, paper-johansen-1991, paper-gatev-2006, book-tsay, lib-statsmodels, doc-statsmodels-tsa]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2028-12-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents, technical-trader]
related: [arima-family.md, state-space-kalman-bsts.md, ../quant-finance/signal-generation-and-ensembles.md, ../../17-quant/mean-reversion-and-pairs.md, ../../10-global-markets/global-factors-india.md]
tags: [pairs, spread, hedge-ratio, half-life, granger, irf, johansen-trace, adf-residual, stat-arb]
---

# VAR, VECM and Cointegration

## Summary
**VAR** models several stationary series jointly (each depends on lags of all). **Cointegration** means a linear
combination of non-stationary price series is stationary — the economic basis of **pairs trading** and statistical
arbitrage. **VECM** is the VAR form for cointegrated series, with an error-correction term that pulls prices back to
equilibrium. Strategy-level guidance for pairs is in `../../17-quant/mean-reversion-and-pairs.md`; this doc covers the
models and code.

## Equations
- **VAR(p):** `y_t = c + A₁ y_{t−1} + … + A_p y_{t−p} + ε_t`, y_t is a k-vector of stationary series (returns, changes).
- **Granger causality:** x Granger-causes y if lags of x improve forecasts of y (a predictive, not causal, statement).
- **Impulse response (IRF):** effect over time of a one-unit shock in one series on the others (e.g. US 10Y yield
  shock → USD/INR → Nifty IT).
- **Cointegration:** `p_A,t − β p_B,t = s_t` stationary for some β (Engle–Granger, `paper-engle-granger-1987`).
- **VECM:** `Δy_t = α βᵀ y_{t−1} + Σ Γ_i Δy_{t−i} + ε_t` — βᵀy is the cointegrating relation, α the adjustment speed
  (Johansen, `paper-johansen-1991`, tests the cointegration rank).

## Tests and workflow (pairs)
1. **Candidate selection with economic logic** (same sector/business, holding company vs subsidiary, cash vs futures,
   two share classes) — avoid brute-force search over all pairs (multiple testing!).
2. Use log prices, adjusted for corporate actions; formation window (e.g. 250 sessions).
3. **Engle–Granger:** regress log p_A on log p_B → β; ADF on residuals with **Engle–Granger critical values**
   (`statsmodels.tsa.stattools.coint` handles this). Or **Johansen** for ≥ 2 series (`coint_johansen`).
4. Spread z-score with rolling mean/std from the formation window; AR(1) half-life to set the time stop.
5. Trade in the following **trading window** only (no re-estimation using trading-window data), with costs and borrow
   constraints (no overnight cash shorting in India → short leg via futures if F&O-listed).
6. Re-test cointegration periodically; stop the pair when it breaks.

## Python implementation
```python
import numpy as np
import numpy.typing as npt
import statsmodels.api as sm
from statsmodels.tsa.stattools import coint


def engle_granger(
    log_a: npt.NDArray[np.float64], log_b: npt.NDArray[np.float64]
) -> dict[str, float]:
    """Hedge ratio and cointegration p-value on a formation window (aligned, adjusted log prices)."""
    if log_a.shape != log_b.shape or log_a.size < 120:
        raise ValueError("need >= 120 aligned observations")
    beta = sm.OLS(log_a, sm.add_constant(log_b)).fit().params[1]
    _, pvalue, _ = coint(log_a, log_b)
    return {"beta": float(beta), "pvalue": float(pvalue)}


def spread_zscore(
    log_a: npt.NDArray[np.float64],
    log_b: npt.NDArray[np.float64],
    beta: float,
    mu: float,
    sd: float,
) -> npt.NDArray[np.float64]:
    """z-score in the trading window using formation-window mean/std (no look-ahead)."""
    return ((log_a - beta * log_b) - mu) / sd
```
VAR: `from statsmodels.tsa.api import VAR; res = VAR(df_returns).fit(maxlags=10, ic="aic")`;
`res.test_causality(...)`, `res.irf(10)`. VECM: `statsmodels.tsa.vector_ar.vecm.VECM` with rank from
`select_coint_rank`.

## Financial use cases
- **Pairs / stat-arb:** HDFC Bank vs ICICI Bank-type same-sector pairs, holding companies vs listed subsidiaries,
  cash–futures basis (see `../../14-derivatives/futures-pricing-basis-rollover.md`).
- **Cross-market transmission (VAR/IRF):** US yields, DXY, crude → USD/INR → Indian sectors (inputs to the
  global-markets and commodity-fx support agents; `../../10-global-markets/global-factors-india.md`).
- **Lead–lag:** GIFT Nifty / Nifty futures vs spot; index vs heavyweight constituents (intraday).

## Evaluation
Pair strategy OOS after costs (both legs, futures roll costs), % of pairs that stay cointegrated in the next window,
half-life stability, max adverse excursion of the spread, VAR forecast skill vs univariate baselines.

## Failure modes
Data-mining thousands of pairs (most "cointegrated" pairs are false positives at 5%); look-ahead β; structural breaks
(merger, demerger, regulatory change — e.g. the HDFC–HDFC Bank merger ended that pair); ignoring short constraints and
costs; VAR with too many lags/variables for the sample (k²p parameters); interpreting Granger causality as causation.

## Alternatives
Kalman-filter time-varying hedge ratio (`state-space-kalman-bsts.md`); distance method (`paper-gatev-2006`); PCA
residual stat-arb; ML on spread features.

## References
`paper-engle-granger-1987`, `paper-johansen-1991`, `paper-gatev-2006`, `book-tsay`, statsmodels docs.

## Related
[ARIMA](arima-family.md) · [Kalman](state-space-kalman-bsts.md) · [Signals](../quant-finance/signal-generation-and-ensembles.md) ·
[Mean reversion & pairs](../../17-quant/mean-reversion-and-pairs.md) · [Global factors](../../10-global-markets/global-factors-india.md)

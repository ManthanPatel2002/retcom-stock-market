---
id: ai.foundations.regression-and-econometrics
title: Regression Analysis and Financial Econometrics
domain: artificial-intelligence
subdomain: foundations
topics: [linear-regression, ols, heteroskedasticity, autocorrelation, endogeneity, panel-data, fama-macbeth, event-study, time-series-statistics]
markets: [global, IN]
asset_classes: [equity, index, multi]
tech_stack: [statsmodels, numpy, polars]
doc_type: concept
sources: [lib-statsmodels, book-tsay, book-fpp3, paper-fama-french-1993, book-islp]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2029-12-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents, fundamental-trader, news-trader]
related: [statistics-and-hypothesis-testing.md, ../machine-learning/linear-and-kernel-models.md, ../time-series/arima-family.md, ../quant-finance/cross-sectional-ranking-and-factor-models.md, ../../17-quant/factor-investing-india.md]
tags: [beta, capm, factor-regression, newey-west, rolling-regression, abnormal-return, car, pead]
---

# Regression Analysis and Financial Econometrics

## Summary
Regression estimates how a target moves with explanatory variables. In finance it gives **betas** (exposure to the
market or factors), **hedge ratios**, **factor premia** (cross-sectional regressions), and **abnormal returns**
around events (event studies). Econometrics adds the corrections that financial data needs: robust standard
errors, careful timing, and awareness that correlation is not causation.

## Core concepts
- **OLS model** `y = Xβ + ε`, `E[ε|X] = 0`. Assumptions: linearity, exogeneity, no perfect collinearity,
  homoskedastic and uncorrelated errors (for classic SEs).
- **Violations common in markets:** heteroskedasticity (volatility clustering) and autocorrelation → use White/HAC
  SEs; **endogeneity** (omitted variables, reverse causality) → coefficients are not causal; **non-stationarity** →
  spurious regressions (regress price levels on each other and get high R² by accident).
- **R²** on returns is usually tiny (0.1–2% out of sample can still be economically useful); never compare with R²
  of price-level models.
- **Panel data** (stocks × time): pooled OLS, fixed effects, **Fama–MacBeth** (cross-sectional regression each period,
  then average coefficients and use their time-series SE) — the standard for factor premia.
- **Time-series statistics:** autocorrelation (ACF/PACF), stationarity, differencing, lag selection (AIC/BIC) — see
  `../time-series/arima-family.md`.

## Key formulas
- **CAPM / market model:** `r_i,t − r_f = α_i + β_i (r_m,t − r_f) + ε_i,t`. β = Cov(r_i, r_m)/Var(r_m).
- **Multi-factor:** add SMB, HML, momentum, quality factor returns (India factor data: see `../../17-quant/factor-investing-india.md`).
- **Event study:** abnormal return `AR_i,t = r_i,t − (α̂_i + β̂_i r_m,t)` with α, β estimated in a clean window before
  the event (e.g. t−250 to t−30); cumulative `CAR(t1,t2) = Σ AR`. Test mean CAR across events (cross-sectional t, or
  BMP test for event-induced variance).
- **Fama–MacBeth:** for each date t, regress `r_{i,t+1}` on characteristics `z_{i,t}` → `λ̂_t`; premium = mean(λ̂_t),
  SE = std(λ̂_t)/√T (HAC if overlapping).

## Financial use cases
| Use | Who in Retcom |
|---|---|
| Stock beta to Nifty for hedging and risk heat | risk engine, option-trader (index hedge) |
| Results-day abnormal return, post-earnings drift (PEAD) measurement | fundamental-trader, news-trader |
| Does a news-sentiment score predict next-day abnormal return? | news-trader research |
| Factor exposures of a strategy's returns (is it just momentum?) | performance-reviewer |
| Pair hedge ratio (with cointegration test) | `../time-series/var-vecm-cointegration.md` |

## Python implementation
```python
import numpy as np
import numpy.typing as npt
import statsmodels.api as sm


def market_model(
    stock: npt.NDArray[np.float64], market: npt.NDArray[np.float64]
) -> dict[str, float]:
    """Alpha/beta with HAC SEs on aligned excess returns (same dates, no NaN)."""
    if stock.shape != market.shape or stock.size < 60:
        raise ValueError("need >= 60 aligned observations")
    res = sm.OLS(stock, sm.add_constant(market)).fit(cov_type="HAC", cov_kwds={"maxlags": 5})
    return {
        "alpha": float(res.params[0]),
        "beta": float(res.params[1]),
        "t_alpha": float(res.tvalues[0]),
        "r2": float(res.rsquared),
    }


def abnormal_returns(
    stock: npt.NDArray[np.float64], market: npt.NDArray[np.float64], est: slice, event: slice
) -> npt.NDArray[np.float64]:
    """Market-model abnormal returns in the event window, parameters from the estimation window only."""
    p = market_model(stock[est], market[est])
    return stock[event] - (p["alpha"] + p["beta"] * market[event])
```
Rolling betas: compute with a window (e.g. 250 days) using only past data; with polars use `rolling_cov`/`rolling_var`
over the time-sorted frame.

## Integration in Retcom
- Event timestamps must be the **exchange filing time** (`filed_on`), and the event day is the first session after the
  filing if it came after market hours (see `../../19-events/results-season-playbook.md`).
- Store estimated betas with `as_of`, window length and data snapshot id; never recompute silently with future data.

## Evaluation
Out-of-sample stability of β (rolling), residual diagnostics (Ljung–Box, ARCH test), VIF for collinearity, and for
predictive regressions an out-of-sample R² versus the historical-mean benchmark.

## Strengths, limitations, failure modes
- **Strengths:** interpretable, fast, few parameters — the first baseline for any predictive question.
- **Failure modes:** overlapping returns (e.g. monthly returns sampled daily) inflate t-stats → use HAC with enough
  lags or non-overlapping samples; survivorship bias in the stock universe; look-ahead in characteristics (fundamentals
  used before filing); confusing in-sample fit with predictability; beta instability around regime changes and
  corporate actions (adjust prices first).

## Alternatives
Regularised regression (ridge/lasso) for many predictors; quantile regression for tails; robust regression (Huber)
for outliers; Kalman-filter time-varying beta (`../time-series/state-space-kalman-bsts.md`); tree models for
non-linear effects.

## References
statsmodels docs (`lib-statsmodels`), `book-tsay`, `book-fpp3`, `paper-fama-french-1993`, `book-islp`.

## Related
[Hypothesis testing](statistics-and-hypothesis-testing.md) · [Linear ML models](../machine-learning/linear-and-kernel-models.md) ·
[Factor models](../quant-finance/cross-sectional-ranking-and-factor-models.md) · [Factor investing India](../../17-quant/factor-investing-india.md)

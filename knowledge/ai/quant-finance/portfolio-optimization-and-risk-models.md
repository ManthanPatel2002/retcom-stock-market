---
id: ai.quant-finance.portfolio-optimization-and-risk-models
title: Portfolio Optimisation and Risk Modelling (mean-variance, shrinkage, risk parity, HRP, Black-Litterman, risk budgets)
domain: quantitative-finance
subdomain: quant-finance
topics: [portfolio-optimization, mean-variance, covariance-shrinkage, risk-parity, hrp, black-litterman, factor-risk-model, risk-budgeting, position-sizing, stress-testing]
markets: [IN, global]
asset_classes: [equity, multi]
tech_stack: [numpy, scipy, scikit-learn]
doc_type: how-to
sources: [paper-markowitz-1952, paper-ledoit-wolf-2004, paper-hrp-2016, paper-black-litterman-1992, book-boyd-cvx, lib-scikit-learn]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2028-12-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [risk-manager, financial-advisor, coding-agents]
related: [../foundations/linear-algebra-and-optimization.md, ../foundations/financial-math-and-risk-statistics.md, cross-sectional-ranking-and-factor-models.md, ../../16-risk-and-portfolio/portfolio-allocation.md, ../../16-risk-and-portfolio/risk-of-ruin-and-drawdown-control.md]
tags: [markowitz, efficient-frontier, ledoit-wolf, risk-parity, erc, hrp, black-litterman, heat, correlation, turnover]
---

# Portfolio Optimisation and Risk Models

## Summary
Portfolio construction turns a set of candidate positions into weights that respect risk limits. Textbook
**mean-variance** is fragile because expected returns are poorly estimated; robust practice uses **shrunk
covariances**, **risk-based weighting** (volatility targeting, risk parity, HRP) and **hard limits**. Retcom's current
approach is **fixed fractional risk per trade (0.5% of the agent sub-account) + heat/sector/day limits** in the risk
engine — a simple, robust form of risk budgeting **[Strategy]**. Concepts (MPT, CAPM, Black–Litterman) are covered in
`../../16-risk-and-portfolio/portfolio-allocation.md`; this doc is the implementation view.

## Methods
| Method | Needs | Pros | Cons |
|---|---|---|---|
| Fixed fractional risk per trade (current) | Stop distance, account equity | Simple, robust to estimation error, aligns with stops | Ignores correlations unless heat/sector caps added |
| Volatility targeting | σ forecasts | Stabilises risk over regimes | Pro-cyclical de-risking after shocks |
| **Mean-variance** (`paper-markowitz-1952`) | μ, Σ | Optimal if inputs are right | Error-maximising: tiny μ changes → extreme weights |
| Minimum variance | Σ only | No return forecasts | Concentrates in low-vol stocks/sectors |
| Risk parity / equal risk contribution | Σ | Diversified risk | Needs leverage for return targets; Σ errors still matter |
| **HRP** (`paper-hrp-2016`) | Σ, correlation clustering | No matrix inversion; stable | Heuristic; results depend on linkage |
| **Black–Litterman** (`paper-black-litterman-1992`) | Market weights, Σ, views with confidence | Blends model/agent views with an equilibrium prior | Specifying view confidence is subjective |

## Covariance estimation
Sample covariance is noisy/singular for many stocks (`../foundations/linear-algebra-and-optimization.md`). Use
**Ledoit–Wolf shrinkage** (`paper-ledoit-wolf-2004`, `sklearn.covariance.LedoitWolf`), a **factor model**
`Σ = B F Bᵀ + D`, or EWMA covariance for recent regimes. Stress-test with crisis correlations (2008, Mar 2020) — in
sell-offs correlations jump toward 1 and diversification disappears.

## Risk contributions
For weights w: portfolio σ_p = √(wᵀΣw); marginal contribution `∂σ_p/∂w = Σw/σ_p`; risk contribution
`RC_i = w_i (Σw)_i / σ_p` (sums to σ_p). Use it to show users what drives portfolio risk.

## Python: Ledoit–Wolf + long-only minimum variance with caps
```python
import numpy as np
import numpy.typing as npt
from scipy.optimize import minimize
from sklearn.covariance import LedoitWolf


def min_variance_weights(
    returns: npt.NDArray[np.float64], cap: float = 0.10
) -> npt.NDArray[np.float64]:
    """Long-only, fully invested, per-name cap. returns: T x N (training window only, no NaN)."""
    n = returns.shape[1]
    if cap * n < 1:
        raise ValueError("cap too small to be fully invested")
    cov = LedoitWolf().fit(returns).covariance_
    res = minimize(
        lambda w: w @ cov @ w,
        np.full(n, 1 / n),
        method="SLSQP",
        bounds=[(0.0, cap)] * n,
        constraints=[{"type": "eq", "fun": lambda w: w.sum() - 1}],
        options={"maxiter": 500, "ftol": 1e-12},
    )
    if not res.success:
        raise RuntimeError(f"optimiser failed: {res.message}")
    return res.x


def risk_contributions(
    w: npt.NDArray[np.float64], cov: npt.NDArray[np.float64]
) -> npt.NDArray[np.float64]:
    sp = float(np.sqrt(w @ cov @ w))
    return w * (cov @ w) / sp
```
Convert weights to quantities with `Decimal` money and lot sizes/tick sizes; round down to respect limits.

## Integration in Retcom (where optimisation could help)
- **Risk-manager heat check:** replace "sum of position risks" with a correlation-aware portfolio risk (ES using forecast
  vols + shrunk correlations) as an additional limit, not a replacement.
- **Long-term portfolio book:** weights for the leader's long-term portfolio (ranked candidates) via HRP or capped
  risk parity with sector caps.
- **Agent capital allocation:** today a rule (expectancy × √n, shrunk, bounded 0.05–0.40, max ±0.05/week). An optimiser
  over agent return streams is possible later but has few observations → keep the rule **[Strategy]**.

## Evaluation
Out-of-sample portfolio volatility vs target, realised drawdown and ES, turnover and costs, concentration (effective
number of bets = 1/Σw² or from risk contributions), and comparison with equal weight (1/N is a hard benchmark).

## Failure modes
Using in-sample μ estimates in mean-variance; optimising on the evaluation window; ignoring liquidity (weights not
tradable), lot sizes and costs; frequent rebalancing on noise; correlations from calm periods; forgetting that options
positions need Greek-based, not linear, risk aggregation (`../options-analytics/options-strategy-backtesting-and-risk.md`).

## References
`paper-markowitz-1952`, `paper-ledoit-wolf-2004`, `paper-hrp-2016`, `paper-black-litterman-1992`, `book-boyd-cvx`.

## Related
[Linear algebra & optimisation](../foundations/linear-algebra-and-optimization.md) · [Risk statistics](../foundations/financial-math-and-risk-statistics.md) ·
[Ranking](cross-sectional-ranking-and-factor-models.md) · [Portfolio allocation](../../16-risk-and-portfolio/portfolio-allocation.md) · [Drawdown control](../../16-risk-and-portfolio/risk-of-ruin-and-drawdown-control.md)

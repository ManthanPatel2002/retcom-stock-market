---
id: ai.time-series.state-space-kalman-bsts
title: State-space Models, Kalman Filters and Bayesian Structural Time Series (BSTS)
domain: quantitative-finance
subdomain: time-series
topics: [state-space-models, kalman-filter, time-varying-beta, local-level, unobserved-components, bayesian-structural-time-series, causal-impact]
markets: [IN, global]
asset_classes: [equity, index, multi]
tech_stack: [statsmodels, numpy, pymc]
doc_type: how-to
sources: [paper-kalman-1960, paper-brodersen-2015, book-durbin-koopman, lib-statsmodels, doc-statsmodels-tsa, book-fpp3]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2028-12-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents]
related: [var-vecm-cointegration.md, arima-family.md, ../foundations/regression-and-econometrics.md, ../machine-learning/regime-detection-hmm-and-bayesian.md]
tags: [kalman, filtering, smoothing, dynamic-hedge-ratio, unobserved-components, causalimpact, intervention-analysis]
---

# State-space Models, Kalman Filters, BSTS

## Summary
A **state-space model** separates an unobserved state (true trend, time-varying beta, fair spread) from noisy
observations. The **Kalman filter** (`paper-kalman-1960`) updates the state estimate optimally (for linear-Gaussian
models) as each observation arrives — ideal for **time-varying hedge ratios**, **smoothing noisy signals without lag
artefacts of moving averages**, and **missing data**. **Bayesian structural time series** (`paper-brodersen-2015`)
build a series from components (trend, seasonality, regression) and are best known for **causal impact** analysis
(what would have happened without an event?).

## Equations (linear Gaussian)
- Observation: `y_t = Z_t α_t + ε_t`, ε ~ N(0, H)
- State: `α_{t+1} = T_t α_t + η_t`, η ~ N(0, Q)
- **Filter (predict → update):** `α̂_{t|t−1} = T α̂_{t−1}`, `P_{t|t−1} = T P Tᵀ + Q`; innovation `v_t = y_t − Z α̂_{t|t−1}`,
  `F_t = Z P_{t|t−1} Zᵀ + H`; gain `K_t = P_{t|t−1} Zᵀ F_t⁻¹`; `α̂_t = α̂_{t|t−1} + K_t v_t`; `P_t = (I − K_t Z) P_{t|t−1}`.
- **Smoother** (Rauch–Tung–Striebel) uses all data → **look-ahead** for backtests; use **filtered** estimates only.
- Signal-to-noise ratio Q/H controls responsiveness (higher → faster adaptation, noisier estimates).

## Financial use cases
| Use | Model |
|---|---|
| Dynamic hedge ratio for pairs | State = [β_t, α_t] random walk; observation `log p_A = α_t + β_t log p_B + ε_t` |
| Time-varying market beta for risk | Same with stock vs index returns |
| Noise-reduced trend for signals | Local level / local linear trend model |
| Fill missing or stale ticks | Filtering handles missing y_t naturally (skip the update) |
| Causal impact of an event (policy change, index inclusion) on a stock/sector | BSTS with control series (peers not affected) |
| Macro nowcasting with mixed frequencies | Dynamic factor models in state-space form |

## Python implementation
```python
import numpy as np
import numpy.typing as npt


def kalman_dynamic_beta(
    y: npt.NDArray[np.float64], x: npt.NDArray[np.float64], q: float = 1e-5, r: float = 1e-3
) -> npt.NDArray[np.float64]:
    """Filtered [alpha_t, beta_t] for y_t = alpha_t + beta_t x_t + e_t with random-walk states. No smoothing."""
    n = y.size
    if x.size != n or n < 2:
        raise ValueError("x and y must align and have >= 2 points")
    state, P = np.zeros(2), np.eye(2)
    Q, out = q * np.eye(2), np.empty((n, 2))
    for t in range(n):
        P = P + Q  # predict (T = I)
        z = np.array([1.0, x[t]])
        if not np.isnan(y[t]):  # missing observation → skip update
            f = z @ P @ z + r
            k = P @ z / f
            state = state + k * (y[t] - z @ state)
            P = P - np.outer(k, z) @ P
        out[t] = state  # estimate using data up to and including t
    return out
```
Use `out[t]` for decisions **after** bar t closes. For estimated (not hand-set) Q and H, use
`statsmodels.tsa.statespace` (`UnobservedComponents`, `MLEModel`, or `sm.tsa.UnobservedComponents(y, level="llevel",
exog=...)`), fitted by maximum likelihood on training data only.

**BSTS / causal impact:** the original is the R package CausalImpact (`paper-brodersen-2015`). In Python, build an
unobserved-components model with control regressors in statsmodels, or a Bayesian version in PyMC; third-party Python
ports exist but check maintenance before using **[Uncertain]**. Key assumption: control series are not affected by the
event and their relationship with the target is stable.

## Evaluation
Out-of-sample hedge effectiveness (variance of the hedged spread vs static OLS β), innovation diagnostics (standardised
innovations ≈ i.i.d. N(0,1)), sensitivity to Q/H, causal-impact placebo tests (fake event dates should show no effect).

## Failure modes
Using smoothed states (look-ahead); Q/H tuned on the test period; filter divergence from bad initial P; treating BSTS
"causal" effects as proof when controls are contaminated (e.g. a sector-wide policy hits the controls too).

## Alternatives
Rolling OLS (simpler, laggy), EWMA regressions, regime-switching models, particle filters for non-Gaussian/non-linear states.

## References
`paper-kalman-1960`, `book-durbin-koopman`, `paper-brodersen-2015`, statsmodels state-space docs, `book-fpp3`.

## Related
[VAR/VECM/cointegration](var-vecm-cointegration.md) · [ARIMA](arima-family.md) · [Regression](../foundations/regression-and-econometrics.md) ·
[Regime models](../machine-learning/regime-detection-hmm-and-bayesian.md)

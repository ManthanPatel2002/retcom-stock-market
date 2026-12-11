---
id: ai.machine-learning.regime-detection-hmm-and-bayesian
title: Market Regime Detection — Rules, Hidden Markov Models, Markov Switching and Bayesian Models
domain: artificial-intelligence
subdomain: machine-learning
topics: [market-regime, hidden-markov-model, markov-switching, bayesian-models, change-point-detection, regime-classification]
markets: [IN, global]
asset_classes: [index, equity, options]
tech_stack: [hmmlearn, statsmodels, pymc, scikit-learn]
doc_type: how-to
sources: [paper-rabiner-1989, paper-hamilton-1989, lib-hmmlearn, lib-statsmodels, lib-pymc, book-bda3]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2028-06-12
version: 1.0.0
license: internal
reliability: medium
status: draft
agents: [financial-advisor, coding-agents, option-trader, technical-trader]
related: [unsupervised-learning-and-anomaly-detection.md, ../foundations/probability-bayesian-and-information-theory.md, ../time-series/garch-family.md, ../../20-recommendation-playbooks/recommendation-framework.md, ../../06-crises-and-cycles/market-cycles.md]
tags: [regime, hmm, viterbi, forward-filter, smoothing-leak, markov-switching, bocpd, india-vix, breadth]
---

# Market Regime Detection

## Summary
A **regime** is a persistent market state (e.g. trending-calm, ranging-calm, high-volatility sell-off) in which
strategies behave differently. Retcom already uses a **rule-based regime classifier** (`advisor/regime.py`, framework
§2 in `../../20-recommendation-playbooks/recommendation-framework.md`) to decide which styles are allowed. ML/statistical
regime models (HMM, Markov switching, GMM, Bayesian change-point) can add **probabilities** and earlier detection —
but must beat the rules out of sample and must never use smoothed (future-informed) states in backtests.

## Approaches
| Approach | Output | Pros | Cons |
|---|---|---|---|
| **Rules** (current) | Discrete label from thresholds (MA slope, India VIX, breadth) | Transparent, stable, no fitting | Thresholds hand-set; lag |
| **GMM** on features | Soft cluster probabilities per day | Simple, probabilistic | Ignores time persistence → flickers |
| **Hidden Markov Model** (`paper-rabiner-1989`) | Hidden state probabilities with transition matrix | Persistence built in; probabilistic | Label switching; local optima (EM); Gaussian emissions miss fat tails |
| **Markov-switching regression/AR** (`paper-hamilton-1989`) | Regime-dependent mean/variance; filtered probabilities | Econometric, interpretable | Few regimes, slow, sensitive to start values |
| **Bayesian change-point** (BOCPD) | P(change at t) online | Detects breaks quickly | Tuning of hazard rate; false alarms |
| **Supervised classifier** | P(regime label) where labels come from rules computed with hindsight | Uses many features | Labels themselves use future data → only for features at t, careful |

## HMM essentials
- Hidden states s_t ∈ {1..K}; transitions `A_ij = P(s_t=j | s_{t−1}=i)`; emissions `p(x_t | s_t)` (Gaussian on returns,
  vol, breadth).
- **Forward algorithm** → filtered `P(s_t | x_1..x_t)` — **the only probability allowed for trading decisions and
  backtests.**
- **Forward–backward smoothing** → `P(s_t | x_1..x_T)` uses future data. `hmmlearn`'s `predict`/`predict_proba` on a whole
  sequence return Viterbi / smoothed results → **look-ahead if used for historical signals**. Compute filtered
  probabilities incrementally (run on data up to t only, take the last row) or implement the forward pass.
- Order states by a statistic (e.g. state mean volatility) after each fit to fix label switching.

## Python sketch (filtered probabilities, no look-ahead)
```python
import numpy as np
import numpy.typing as npt
from hmmlearn.hmm import (
    GaussianHMM,
)  # optional dependency; maintenance is limited (see library guide)


def fit_hmm(X_train: npt.NDArray[np.float64], k: int = 3, seed: int = 7) -> GaussianHMM:
    m = GaussianHMM(n_components=k, covariance_type="full", n_iter=500, random_state=seed)
    return m.fit(X_train)


def filtered_last_state_prob(
    model: GaussianHMM, X_upto_t: npt.NDArray[np.float64]
) -> npt.NDArray[np.float64]:
    """P(s_t | x_1..x_t): posterior of the LAST row when only data up to t is passed (smoothing = filtering at the end)."""
    return model.predict_proba(X_upto_t)[-1]
```
(Calling this for every t is O(T²); for long backtests implement the scaled forward recursion once.)
`statsmodels.tsa.regime_switching.MarkovRegression` gives `filtered_marginal_probabilities` and
`smoothed_marginal_probabilities` — use the **filtered** ones.

## Bayesian models (beyond regimes)
- **Hierarchical models** (PyMC): partial pooling of win rates or alphas across agents/styles/sectors (shrinks noisy
  groups toward the global mean). Useful for the performance reviewer.
- **Bayesian regression** for small samples with informative priors (e.g. beta near 1).
- **Bayesian structural time series** — see `../time-series/state-space-kalman-bsts.md`.

## Features commonly used
Index 20/60-day return and slope, realised vol, India VIX level and change, advance–decline breadth and % above 50-DMA,
cross-sectional dispersion, credit/FX stress proxies (USD/INR move, crude), FII flows. All trailing, point-in-time.

## Evaluation
- Does conditioning on the model's regime improve **strategy** outcomes OOS versus the rule classifier? (e.g. expectancy
  of breakout strategy when the model says "trend" vs rules say "trend").
- Regime persistence (average duration), switching frequency (flicker), detection delay at known events (Mar 2020,
  Jun 2024 election-day fall) using filtered probabilities only.
- Stability of fitted states across refits.

## Failure modes
Smoothed-state look-ahead (the classic error — backtests look brilliant); too many states (each with few
observations); refitting daily so states change meaning; Gaussian emissions underestimating crash regimes; using a
regime model to justify trading during event risk that the news-check should block.

## Integration in Retcom
Any model regime is an **input** to `advisor regime` alongside rules, shown with probability; the allowed-styles
decision stays rule-based until the model passes the gates and the user approves.

## References
`paper-rabiner-1989`, `paper-hamilton-1989`, hmmlearn / statsmodels regime-switching docs, PyMC docs, `book-bda3`.

## Related
[Unsupervised](unsupervised-learning-and-anomaly-detection.md) · [Bayes](../foundations/probability-bayesian-and-information-theory.md) ·
[GARCH](../time-series/garch-family.md) · [Recommendation framework](../../20-recommendation-playbooks/recommendation-framework.md) · [Market cycles](../../06-crises-and-cycles/market-cycles.md)

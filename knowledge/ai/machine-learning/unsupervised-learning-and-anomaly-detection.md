---
id: ai.machine-learning.unsupervised-learning-and-anomaly-detection
title: Unsupervised Learning — K-Means, Gaussian Mixtures, PCA, Clustering and Anomaly Detection (Isolation Forest)
domain: artificial-intelligence
subdomain: machine-learning
topics: [k-means, gaussian-mixture-models, pca, hierarchical-clustering, dimensionality-reduction, anomaly-detection, isolation-forest, data-quality]
markets: [IN, global]
asset_classes: [equity, multi]
tech_stack: [scikit-learn, scipy, numpy]
doc_type: how-to
sources: [book-esl, paper-isolation-forest-2008, lib-scikit-learn, paper-hrp-2016, book-murphy-pml]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2028-12-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents, technical-trader, fundamental-trader, money-flows]
related: [regime-detection-hmm-and-bayesian.md, feature-engineering-and-selection.md, ../foundations/linear-algebra-and-optimization.md, ../quant-finance/portfolio-optimization-and-risk-models.md, ../../03-fundamental-analysis/earnings-quality-red-flags.md]
tags: [clustering, gmm, em, bic, silhouette, pca-factors, outliers, bad-ticks, peer-groups]
---

# Unsupervised Learning and Anomaly Detection

## Summary
Unsupervised methods find **structure without labels**: groups of similar stocks (peers), market states (regimes),
compressed factors (PCA), and unusual observations (anomalies). In Retcom they are most valuable for **data quality**
(bad ticks, broken corporate-action adjustments), **peer groups** for relative valuation and diversification, and
**regime inputs**. They do not produce trading signals by themselves.

## Methods
| Method | Idea | Key choices | Market use |
|---|---|---|---|
| **K-means** | Minimise within-cluster squared distance; hard assignment | k (elbow, silhouette, stability); scaling; k-means++ init | Group stocks by return/vol/fundamental profile |
| **Gaussian Mixture Model (GMM)** | Data = mixture of K Gaussians, fitted by EM; soft probabilities | K by BIC; covariance type (`full`, `diag`) | Regime states from (return, vol, breadth) with probabilities |
| **Hierarchical clustering** | Merge closest clusters (Ward/average linkage) into a tree | Distance `√(2(1−ρ))` for correlations | Correlation-based peer groups; HRP portfolios (`paper-hrp-2016`) |
| **PCA** | Orthogonal directions of max variance | Standardise; number of components by explained variance / stability | Statistical factors; residual returns; compress features |
| **Isolation Forest** (`paper-isolation-forest-2008`) | Anomalies are isolated by fewer random splits | `contamination`, n_estimators | Bad ticks, abnormal volume/price combos, unusual filings ratios |
| **Robust z-score / MAD rules** | Distance from median in MAD units | Threshold (e.g. > 6 MAD) | First-line data validation (cheaper than ML) |
| **Local Outlier Factor** | Density relative to neighbours | k neighbours | Small, low-dimensional sets |

## Financial use cases
1. **Data validation before every model/backtest** (most important): flag returns > 6 MAD from the stock's own median
   that coincide with no corporate action and no news → quarantine for review. Simple rules first, Isolation Forest second.
2. **Peer groups** for relative valuation/RS when official sector tags are too coarse: hierarchical clustering on 1-year
   daily return correlations, re-estimated quarterly with fixed labels mapped by overlap.
3. **Market factor extraction:** PC1 of Nifty 500 returns ≈ market; PC2/PC3 often size/sector tilts **[Opinion]** —
   residuals feed mean-reversion/stat-arb research.
4. **Regime features:** GMM probabilities on (20-day return, 20-day vol, breadth) — see regime doc.
5. **Fundamental outlier screen:** Isolation Forest over accrual, cash conversion, receivable-days changes to queue
   companies for the forensic checklist (a human/rules decide, not the model).

## Python implementation
```python
import numpy as np
import numpy.typing as npt
from sklearn.ensemble import IsolationForest
from sklearn.mixture import GaussianMixture
from sklearn.preprocessing import StandardScaler


def robust_return_outliers(r: npt.NDArray[np.float64], k: float = 6.0) -> npt.NDArray[np.bool_]:
    """Flag returns more than k MADs from the median (1-D, NaN ignored)."""
    med = np.nanmedian(r)
    mad = np.nanmedian(np.abs(r - med)) * 1.4826
    return np.abs(r - med) > k * max(mad, 1e-12)


def fit_gmm_regimes(
    X_train: npt.NDArray[np.float64], k_max: int = 5, seed: int = 7
) -> tuple[StandardScaler, GaussianMixture]:
    """Choose K by BIC on training data only."""
    scaler = StandardScaler().fit(X_train)
    Z = scaler.transform(X_train)
    models = [
        GaussianMixture(k, covariance_type="full", n_init=5, random_state=seed).fit(Z)
        for k in range(1, k_max + 1)
    ]
    return scaler, min(models, key=lambda m: m.bic(Z))


def isolation_scores(
    X_train: npt.NDArray[np.float64], X_new: npt.NDArray[np.float64], seed: int = 7
) -> npt.NDArray[np.float64]:
    model = IsolationForest(n_estimators=300, contamination="auto", random_state=seed).fit(X_train)
    return -model.score_samples(X_new)  # higher = more anomalous
```

## Evaluation
- Clustering: silhouette / BIC, **stability** (adjusted Rand index between fits on bootstrapped or shifted windows),
  economic sense (cluster profiles), and downstream value (does using clusters improve the ranker OOS?).
- Anomaly detection: precision on a hand-checked sample of flags (e.g. review 50 flags/month); recall on injected
  synthetic errors (fake split, zero-price tick).
- PCA: explained variance stability over rolling windows; factor loadings' sign stability.

## Failure modes
**Label switching** (cluster 2 today ≠ cluster 2 next month — map by centroid overlap); fitting on the full sample
(look-ahead for regimes); unscaled features; treating clusters as causal "types"; anomaly detectors flagging every
results day (real news is not a data error — join with the corporate announcements feed).

## Alternatives
HMM for regimes with temporal persistence (`regime-detection-hmm-and-bayesian.md`); autoencoder reconstruction error
for anomalies in high dimensions (rarely needed here); official sector classification as the default peer set.

## References
`book-esl` ch. 14, `paper-isolation-forest-2008`, `paper-hrp-2016`, scikit-learn clustering/mixture/ensemble docs, `book-murphy-pml`.

## Related
[Regimes](regime-detection-hmm-and-bayesian.md) · [Features](feature-engineering-and-selection.md) · [Linear algebra/PCA](../foundations/linear-algebra-and-optimization.md) ·
[Portfolio (HRP)](../quant-finance/portfolio-optimization-and-risk-models.md) · [Red flags](../../03-fundamental-analysis/earnings-quality-red-flags.md)

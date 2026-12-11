---
id: ai.machine-learning.linear-and-kernel-models
title: Linear and Kernel Models — Linear/Logistic Regression, Ridge, Lasso, Elastic Net, SVM, KNN
domain: artificial-intelligence
subdomain: machine-learning
topics: [linear-regression, logistic-regression, ridge, lasso, elastic-net, svm, knn, regularization, baselines]
markets: [global, IN]
asset_classes: [multi]
tech_stack: [scikit-learn, statsmodels]
doc_type: concept
sources: [book-esl, book-islp, paper-tibshirani-lasso-1996, paper-zou-hastie-2005, paper-cortes-vapnik-1995, lib-scikit-learn]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2028-12-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents]
related: [../foundations/regression-and-econometrics.md, tree-ensembles-and-boosting.md, validation-and-leakage.md, feature-engineering-and-selection.md]
tags: [baseline, l1, l2, regularisation, sgd, kernel, rbf, nearest-neighbour, logit]
---

# Linear and Kernel Models

## Summary
Linear models are the **mandatory baseline** for every Retcom prediction task: fast, stable, interpretable, and hard
to beat by much on noisy financial targets. Regularisation (ridge, lasso, elastic net) controls overfitting when
features are many or correlated. SVMs and KNN add non-linearity via kernels/neighbourhoods but scale poorly and are
rarely the best choice for large tabular market data.

## Models
| Model | Objective | Use when | Watch out |
|---|---|---|---|
| **Linear regression (OLS)** | min ‖y − Xβ‖² | Continuous target, few features, interpretation | Outliers, collinearity |
| **Ridge (L2)** | + λ‖β‖² | Many correlated features (momentum windows) | All features kept; scale first |
| **Lasso (L1)** (`paper-tibshirani-lasso-1996`) | + λ‖β‖₁ | Sparse selection | Picks one of correlated features arbitrarily; unstable selection |
| **Elastic net** (`paper-zou-hastie-2005`) | + λ(α‖β‖₁ + (1−α)/2‖β‖²) | Correlated groups + sparsity | Two hyper-parameters |
| **Logistic regression** | min log loss (+ penalty) | Binary/multiclass probability (barrier hit, direction) | Well calibrated by construction if not over-regularised; class imbalance |
| **SVM** (`paper-cortes-vapnik-1995`) | max margin, hinge loss; kernels (RBF) | Medium data, non-linear boundary | O(n²)–O(n³) training; no native probabilities (Platt scaling); scale features |
| **KNN** | majority/average of k nearest neighbours | Analogue search ("find similar past setups") | Curse of dimensionality; slow at prediction; needs scaling; leakage if neighbours from future |

## How they work (essentials)
- **Regularisation path:** fit for a grid of λ; choose by purged/walk-forward CV (`LassoCV` etc. use plain K-fold by
  default — pass a time-aware `cv=` splitter).
- **Standardise** features (z-score per fold, or cross-sectional rank per date) — penalties are scale-dependent.
- **Logistic output** `p = σ(Xβ)` is a probability; class weights or a decision threshold handle imbalance.
- **Kernel trick:** SVM computes similarities `K(x, x')` (RBF `exp(−γ‖x−x'‖²)`) instead of explicit features.
- **KNN analogues** are intuitive for explanations ("10 most similar historical breakouts: 6 hit target") — but
  similarity must be computed only against **earlier** samples.

## Financial use cases
- Baseline cross-sectional return model: ridge on rank-normalised characteristics (strong, cheap benchmark for the
  long-term ranker).
- Setup filter: L2-logistic regression on triple-barrier labels (baseline for the meta-label model).
- Sparse driver discovery: elastic net on macro/flow features for sector returns (interpret, then validate).
- Analogue lookup for the explanation layer: KNN over standardised setup features (display only, not a signal by itself).

## Python implementation
```python
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import log_loss, roc_auc_score


def fit_logit_baseline(X_train, y_train, X_test, y_test, C: float = 0.1) -> dict[str, float]:
    """L2 logistic baseline; scaler is fitted on the training fold only (inside the pipeline)."""
    model = Pipeline(
        [
            ("scale", StandardScaler()),
            ("clf", LogisticRegression(C=C, class_weight="balanced", max_iter=1000)),
        ]
    )
    model.fit(X_train, y_train)
    p = model.predict_proba(X_test)[:, 1]
    return {"log_loss": float(log_loss(y_test, p)), "auc": float(roc_auc_score(y_test, p))}
```
For elastic net with a time-aware CV: `ElasticNetCV(l1_ratio=[.1,.5,.9], cv=list(splits))` where `splits` come from
the purged splitter in `validation-and-leakage.md`.

## Evaluation
Same OOS folds as the complex model; report coefficients with signs (sanity: does momentum have the expected sign?),
coefficient stability across folds, calibration of logistic probabilities.

## Strengths / limitations / failure modes
- **Strengths:** low variance, interpretable, fast retrains, good calibration (logistic).
- **Limitations:** misses interactions/non-linearity unless engineered.
- **Failure modes:** unscaled features; default K-fold CV inside `*CV` estimators (leak); lasso "selected features"
  treated as causal; SVM on 1M rows (too slow); KNN including future neighbours.

## Alternatives / when to choose
Tree ensembles when non-linearities/interactions matter and data ≥ ~10k rows; GAMs (spline features + ridge) for
interpretable non-linearity; Bayesian regression for small samples with priors.

## References
`book-esl` ch. 3–4, 12–13; `book-islp`; `paper-tibshirani-lasso-1996`; `paper-zou-hastie-2005`;
`paper-cortes-vapnik-1995`; scikit-learn linear_model, svm, neighbors docs.

## Related
[Regression & econometrics](../foundations/regression-and-econometrics.md) · [Tree ensembles](tree-ensembles-and-boosting.md) ·
[Validation](validation-and-leakage.md) · [Features](feature-engineering-and-selection.md)

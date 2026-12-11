---
id: ai.machine-learning.tree-ensembles-and-boosting
title: Decision Trees, Random Forests and Gradient Boosting (XGBoost, LightGBM, CatBoost)
domain: artificial-intelligence
subdomain: machine-learning
topics: [decision-tree, random-forest, gradient-boosting, xgboost, lightgbm, catboost, learning-to-rank, lambdarank, monotonic-constraints, early-stopping]
markets: [IN, global]
asset_classes: [equity, multi]
tech_stack: [scikit-learn, xgboost, lightgbm, catboost, shap, optuna]
doc_type: how-to
sources: [paper-breiman-rf-2001, arxiv-1603.02754, paper-lightgbm-2017, arxiv-1706.09516, lib-xgboost, lib-lightgbm, lib-catboost, lib-scikit-learn, arxiv-1705.07874, paper-gu-kelly-xiu-2020]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-12-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents, fundamental-trader, technical-trader, fundtech-trader]
related: [linear-and-kernel-models.md, validation-and-leakage.md, feature-engineering-and-selection.md, ../quant-finance/cross-sectional-ranking-and-factor-models.md, ../governance/explainability-calibration-uncertainty.md, ../libraries/python-library-guide.md]
tags: [gbdt, gbm, xgb, lgbm, ranker, ndcg, shap, early-stopping, categorical]
---

# Decision Trees, Random Forests and Gradient Boosting

## Summary
**Gradient-boosted decision trees (GBDT)** on well-built tabular features are the usual strongest practical model for
cross-sectional stock ranking and setup classification **[Opinion — common practitioner and academic finding, e.g.
`paper-gu-kelly-xiu-2020` found trees and neural nets beat linear models on US data; verify on Indian data]**.
Random forests are a robust, low-tuning alternative. Single decision trees are for explanation only.

## How they work
- **Decision tree:** recursively splits features to reduce impurity (Gini/entropy for classes, MSE for regression).
  High variance; overfits easily.
- **Random forest** (`paper-breiman-rf-2001`): many deep trees on bootstrap samples with random feature subsets; average
  predictions. Low variance; out-of-bag (OOB) score is **not** valid for time series (bootstrap ignores time) — use
  walk-forward folds.
- **Gradient boosting:** add shallow trees sequentially, each fitted to the negative gradient of the loss; learning
  rate η shrinks each step. Regularisation via depth, min child weight, subsampling, L1/L2 on leaf weights.

| Library | Distinctive features | Choose when |
|---|---|---|
| **XGBoost** (`arxiv-1603.02754`) | Second-order (Newton) boosting, `hist` tree method, monotone & interaction constraints, ranking objectives, GPU | General default with strong docs; need constraints. |
| **LightGBM** (`paper-lightgbm-2017`) | Leaf-wise growth, histogram binning, GOSS/EFB, very fast; `LGBMRanker` (lambdarank) | Large data, fast iteration, ranking. Leaf-wise trees overfit small data — cap `num_leaves`, raise `min_data_in_leaf`. |
| **CatBoost** (`arxiv-1706.09516`) | Ordered boosting and ordered target statistics for categoricals (reduces target leakage), symmetric trees | Many categorical features (sector, industry, exchange segment); robust defaults. |

Versions checked 2026-12-12: xgboost 3.4.1, lightgbm 4.7.0, catboost 1.2.10 (none are installed in `stock-market` today
— optional dependencies, add only when a model is approved for build).

## Financial use cases
1. **Cross-sectional ranker** (long-term / swing candidates): per-date groups, target = forward vol-scaled return rank
   bucket, objective `lambdarank`, metric NDCG@k and top-decile spread. See `../quant-finance/cross-sectional-ranking-and-factor-models.md`.
2. **Meta-label classifier** for scanner setups: P(target before stop) → filter and size (the scanner still sets levels).
3. **Volatility regression** with HAR features + calendar/event flags (compare with GARCH/HAR baselines).
4. **Earnings red-flag scoring**: classifier over forensic ratios (`../../03-fundamental-analysis/earnings-quality-red-flags.md`).

## Python implementation (ranking with LightGBM)
```python
import lightgbm as lgb
import numpy as np
import numpy.typing as npt


def fit_ranker(
    X_tr: npt.NDArray[np.float64],
    y_tr: npt.NDArray[np.int64],
    group_tr: npt.NDArray[np.int64],
    X_va: npt.NDArray[np.float64],
    y_va: npt.NDArray[np.int64],
    group_va: npt.NDArray[np.int64],
    seed: int = 7,
) -> lgb.LGBMRanker:
    """Rows sorted by date; group_* = number of stocks per date; y = relevance grade 0..4 (forward-return quintile)."""
    model = lgb.LGBMRanker(
        objective="lambdarank",
        n_estimators=2000,
        learning_rate=0.02,
        num_leaves=15,
        min_child_samples=200,
        subsample=0.7,
        subsample_freq=1,
        colsample_bytree=0.7,
        reg_lambda=1.0,
        random_state=seed,
        verbose=-1,
    )
    model.fit(
        X_tr,
        y_tr,
        group=group_tr,
        eval_set=[(X_va, y_va)],
        eval_group=[group_va],
        eval_at=[20],
        callbacks=[lgb.early_stopping(100, verbose=False)],
    )
    return model
```
The validation set for early stopping must be a **later, purged** time block — not a random split, and not the final test.
Check the current LightGBM docs for parameter names before use (APIs change across major versions).

## Tuning priorities (in order)
1. Learning rate small (0.01–0.05) + early stopping. 2. Tree complexity (`max_depth` 3–6 or `num_leaves` 7–31).
3. Minimum samples per leaf (large: 100–1000 for noisy targets). 4. Row/column subsampling 0.5–0.8.
5. L2 regularisation. Use Optuna with purged CV and record the trial count.

**Monotonic constraints** (XGBoost `monotone_constraints`, LightGBM `monotone_constraints`) encode economic priors
(e.g. higher debt/equity never increases the quality score) and reduce overfitting **[Strategy]**.

## Evaluation and explanation
- OOS by walk-forward fold: rank IC, NDCG@k, top-minus-bottom decile return after costs, turnover.
- Calibrate classifier probabilities (isotonic/Platt on a later fold) before showing them.
- **SHAP** (`arxiv-1705.07874`, `shap` TreeExplainer) for per-prediction reasons in the recommendation's evidence list.
- Compare with ridge/logistic baselines on the **same** folds.

## Strengths / limitations / failure modes
- **Strengths:** handles non-linearity, interactions, missing values (XGB/LGBM learn a default direction), mixed
  scales; fast; strong on tabular data.
- **Limitations:** cannot extrapolate beyond the training range; piecewise-constant outputs; no notion of time order.
- **Failure modes:** random train/validation split; too-deep leaf-wise trees on small Indian datasets; tuning on the
  test fold; feature importance (MDI) taken as truth; class imbalance with accuracy metric; non-deterministic results
  across threads (set `deterministic`/`seed` options and log versions).

## Alternatives
Linear/elastic net (baseline); random forest (less tuning); neural nets (MLP) for very large panels; TabPFN-style
foundation models are emerging but unverified for finance **[Uncertain]**.

## References
`paper-breiman-rf-2001`, `arxiv-1603.02754`, `paper-lightgbm-2017`, `arxiv-1706.09516`, `paper-gu-kelly-xiu-2020`,
library docs (`lib-xgboost`, `lib-lightgbm`, `lib-catboost`), `arxiv-1705.07874`.

## Related
[Linear baselines](linear-and-kernel-models.md) · [Validation](validation-and-leakage.md) · [Features](feature-engineering-and-selection.md) ·
[Ranking & factors](../quant-finance/cross-sectional-ranking-and-factor-models.md) · [Explainability](../governance/explainability-calibration-uncertainty.md)

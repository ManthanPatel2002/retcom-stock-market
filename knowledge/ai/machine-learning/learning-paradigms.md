---
id: ai.machine-learning.learning-paradigms
title: Learning Paradigms — Supervised, Unsupervised, Semi/Self-supervised, Online, Incremental, Ensemble
domain: artificial-intelligence
subdomain: machine-learning
topics: [supervised-learning, unsupervised-learning, semi-supervised, self-supervised, online-learning, incremental-learning, ensemble-learning, classification, regression, ranking, clustering, anomaly-detection]
markets: [global, IN]
asset_classes: [multi]
tech_stack: [scikit-learn, lightgbm, river, pytorch]
doc_type: concept
sources: [book-esl, book-islp, book-murphy-pml, lib-scikit-learn, book-afml]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2028-12-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents]
related: [../README.md, feature-engineering-and-selection.md, validation-and-leakage.md, tree-ensembles-and-boosting.md, unsupervised-learning-and-anomaly-detection.md, regime-detection-hmm-and-bayesian.md, ../../25-ai-ml/ml-for-markets.md]
tags: [task-framing, label, target, concept-drift, partial-fit, stacking, bagging, boosting]
---

# Learning Paradigms

## Summary
Choosing the **learning paradigm** (how the model learns) and the **task type** (what it outputs) comes before
choosing an algorithm. In markets, the most useful framings are usually **cross-sectional ranking** (which stocks
are better than others next month), **classification of setups** (will this breakout reach 1R before −1R), **volatility
regression**, **regime clustering** and **anomaly detection** — not "predict tomorrow's price". The task map in
`../../25-ai-ml/ml-for-markets.md` §1 is the starting point; this doc explains the paradigms behind it.

## Paradigms
| Paradigm | Data | Learns | Market examples | Caveats |
|---|---|---|---|---|
| **Supervised** | features X + labels y | f: X → y | Next-20-day return rank; triple-barrier outcome of a setup; realised vol next week | Labels are noisy; overlapping labels need purging. |
| **Unsupervised** | X only | structure (clusters, components, density) | Regime clusters; peer groups from return correlations; PCA factors | No ground truth; validate by stability and usefulness downstream. |
| **Semi-supervised** | few labels + many unlabelled | uses unlabelled structure | Few hand-labelled news events + thousands of unlabelled headlines | Pseudo-labels can amplify errors. |
| **Self-supervised** | X only, labels made from X | representations (masked prediction, contrastive) | Pretraining embeddings of price windows or filings text; language models | Needs lots of data; representations must still be validated on a real task. |
| **Online** | stream, one sample/batch at a time | updates after each observation | Updating a news-relevance classifier daily; adaptive volatility | Can drift into noise; needs guardrails and rollback. |
| **Incremental** | batches over time | `partial_fit` / warm start | Monthly retrain of a ranker with new data | Catastrophic forgetting in neural nets; check performance on old regimes. |
| **Ensemble** | any | combine many models | Bagged trees (random forest), boosting, stacking of agent views | Correlated members add little; stacking needs out-of-fold predictions. |
| **Reinforcement** | interaction + reward | policy | Execution/sizing policies | Experimental — see `../reinforcement-learning/rl-for-trading.md`. |

## Task types
- **Classification** — discrete label (up/down/flat; barrier hit; red-flag yes/no). Metrics: log loss, AUC, precision
  at k, calibration.
- **Regression** — continuous target (forward return, realised volatility). Metrics: MSE/MAE, out-of-sample R²,
  QLIKE for variance.
- **Ranking** — order items per date (stocks per rebalance day). Metrics: rank IC (Spearman), NDCG@k, top-minus-bottom
  decile spread. LightGBM `LGBMRanker` (lambdarank) groups rows by date.
- **Clustering** — group similar items (regimes, peers). Metrics: silhouette, stability across resamples, downstream value.
- **Anomaly detection** — flag rare/unusual (bad ticks, data glitches, accounting outliers, abnormal volume).
- **Regime classification** — label the market state (trend/range × vol); can be supervised (rules → labels) or
  unsupervised (HMM, GMM). See `regime-detection-hmm-and-bayesian.md`.

## Label design for trading (supervised)
- **Fixed-horizon return sign** — simple but ignores the path and volatility.
- **Triple-barrier label** (`book-afml`): +1 if the upper barrier (e.g. entry + k·ATR) is hit first, −1 if the stop is
  hit first, 0/sign of return at the vertical barrier (time limit). Matches how Retcom trades (stop + target + time
  exit) — the preferred label for setup classifiers **[Strategy]**.
- **Meta-labelling** (`book-afml`): a primary rule (e.g. the technical scanner) proposes trades; a secondary model
  predicts whether to take each one and how big. Fits Retcom well: the scanner keeps generating levels, the model only
  filters/sizes — the model never invents levels.
- **Volatility-scaled forward return** for ranking/regression.

## Online and incremental learning in practice
- Use scikit-learn estimators with `partial_fit` (SGDClassifier, MultinomialNB) or the `river` library for true
  streaming **(optional dependency, not installed)**; tree boosters support continued training (`init_model` in
  LightGBM, `xgb_model` in XGBoost) but periodic full retrains on a rolling window are simpler and easier to audit
  **[Strategy]**.
- Always keep the previous model version registered so rollback is one step (see `../mlops/monitoring-drift-retraining-governance.md`).

## Ensemble learning
- **Bagging** (bootstrap + average) reduces variance → random forests.
- **Boosting** (sequential fitting of residuals) reduces bias → XGBoost/LightGBM/CatBoost.
- **Stacking** — a meta-model learns how to weight base models using **out-of-fold** predictions only.
- **Signal/agent ensembles** — Retcom's consensus engine is a hand-specified ensemble (weights, correlation discount,
  thresholds). Learning those weights is possible but needs many decisions; see `../quant-finance/signal-generation-and-ensembles.md`.

## Choosing a paradigm (decision guide)
1. Do you have trustworthy labels for the exact decision you make? → supervised (with triple-barrier or ranking labels).
2. Labels expensive (news events, filing red flags)? → label a few hundred carefully, use semi-supervised or an LLM
   with human review to bootstrap labels, then supervised.
3. Want structure, not prediction (regimes, peers, data quality)? → unsupervised.
4. Data arrives continuously and the relationship drifts quickly? → scheduled incremental retrain first; online only
   with monitoring.
5. Sequential decisions with costs where actions change future states? → RL, experimental only.

## Failure modes
Framing price-level prediction (non-stationary target); label leakage through overlapping horizons; class imbalance
ignored (most bars are "no trade"); unsupervised clusters relabelled differently on every retrain (label switching);
online models silently drifting.

## References
`book-esl`, `book-islp`, `book-murphy-pml`, `book-afml` (triple-barrier, meta-labelling), scikit-learn docs.

## Related
[Features](feature-engineering-and-selection.md) · [Validation](validation-and-leakage.md) · [Tree ensembles](tree-ensembles-and-boosting.md) ·
[Unsupervised](unsupervised-learning-and-anomaly-detection.md) · [Regimes](regime-detection-hmm-and-bayesian.md) · [ML for markets](../../25-ai-ml/ml-for-markets.md)

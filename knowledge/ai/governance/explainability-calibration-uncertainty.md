---
id: ai.governance.explainability-calibration-uncertainty
title: Explainability, Probability Calibration, Uncertainty Estimation and Confidence Scoring for Financial AI
domain: governance
subdomain: governance
topics: [explainability, shap, feature-importance, calibration, platt-scaling, isotonic-regression, uncertainty-estimation, conformal-prediction, confidence-scoring, human-readable-explanations]
markets: [IN, US]
asset_classes: [multi]
tech_stack: [scikit-learn, shap, numpy]
doc_type: how-to
sources: [arxiv-1705.07874, arxiv-1706.04599, arxiv-2107.07511, lib-shap, lib-scikit-learn, std-nist-ai-rmf]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-06-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents, financial-advisor, performance-reviewer]
related: [provenance-audit-and-security.md, regulation-licensing-and-authorization.md, ../mlops/monitoring-drift-retraining-governance.md, ../quant-finance/signal-generation-and-ensembles.md, ../../25-ai-ml/ml-for-markets.md]
tags: [shap, tree-shap, permutation-importance, reliability-diagram, brier, ece, temperature-scaling, conformal, prediction-interval, confidence-bands, strength, explanation-template]
---

# Explainability, Calibration, Uncertainty and Confidence

## Summary
A recommendation must say **why** (explainability), **how likely** (calibrated probability), and **how uncertain**
(intervals or bands). Retcom already has a confidence module (`advisor/confidence.py`) and agent "strength" values; the
performance reviewer checks calibration of strength vs outcomes. This doc defines the methods and the rule that **a
confidence number shown to a user must be calibrated on out-of-sample data**, otherwise it is shown as a qualitative
band only **[Strategy]**.

## Explainability
| Method | What it explains | Notes |
|---|---|---|
| Rule trace | Which rules/conditions fired | Best for rule-based strategies (most Retcom strategies) — already logged in decisions |
| Coefficients (linear/logistic) | Global effect per standardised feature | Only meaningful with standardised, not-collinear features |
| Permutation importance | Global drop in score when a feature is shuffled | Use time-split validation data; correlated features share importance |
| **SHAP** (`arxiv-1705.07874`; `shap` 0.54.1) | Per-prediction additive attributions; TreeSHAP exact for tree ensembles | Explains the **model**, not causality; background data choice matters |
| Partial dependence / ICE | Shape of the effect | Misleading under strong correlation |
| LLM explanation | Natural-language summary of the above | Must be generated **from** the logged attributions/rules, never invented |
Explanation template for users: top 3 drivers (in words), what would invalidate the idea (stop/conditions), data
`as_of`, and the strategy's out-of-sample record.

## Calibration
A model is calibrated if, among predictions of 60%, about 60% come true.
- **Measure:** reliability diagram (buckets of predicted probability vs observed frequency), **Brier score**
  `mean((p − y)²)`, expected calibration error (ECE). Modern neural nets are often over-confident (`arxiv-1706.04599`).
- **Fix:** Platt scaling (logistic on scores), isotonic regression (monotone, needs more data), temperature scaling
  (neural nets) — fit on a **calibration split after the training split**, never on training data; scikit-learn
  `CalibratedClassifierCV` with time-ordered folds.
- **Agent strength:** treat each agent's strength as a score; calibrate it against paper outcomes per agent after
  n ≥ 30 (performance reviewer). Uncalibrated strengths are shown as bands (low/medium/high), not percentages.

## Uncertainty estimation
| Method | Gives | Use |
|---|---|---|
| Quantile regression (GBM with quantile loss) | Prediction intervals for returns/vol | Range forecasts |
| **Conformal prediction** (`arxiv-2107.07511`) | Distribution-free intervals/sets with coverage guarantee under exchangeability | Wrap any model; use time-aware/adaptive variants because markets are not exchangeable |
| Ensembles (seeds/bootstraps) | Spread of predictions | Disagreement = low confidence |
| Bayesian models | Posterior intervals | Small models (`../foundations/probability-bayesian-and-information-theory.md`) |
| Regime-conditional error stats | Historical error in similar regimes | Simple and honest |
Check **empirical coverage** out of sample (a 90% interval should contain ~90% of outcomes); report coverage by regime.

## Python: reliability table and Brier score
```python
import numpy as np
from numpy.typing import NDArray


def reliability_table(
    p: NDArray[np.float64], y: NDArray[np.int_], bins: int = 10
) -> list[tuple[float, float, int]]:
    """Rows of (mean predicted, observed frequency, count) per probability bucket."""
    if p.shape != y.shape or p.size == 0:
        raise ValueError("p and y must be same non-empty shape")
    idx = np.minimum((p * bins).astype(int), bins - 1)
    rows = []
    for b in range(bins):
        m = idx == b
        if m.any():
            rows.append((float(p[m].mean()), float(y[m].mean()), int(m.sum())))
    return rows


def brier(p: NDArray[np.float64], y: NDArray[np.int_]) -> float:
    return float(np.mean((p - y) ** 2))
```

## Confidence scoring in Retcom (rules)
1. Confidence combines: calibrated model/agent probability, consensus agreement (after correlation discount), data
   freshness, regime fit, and event risk — each component logged.
2. Below thresholds (0.30 intraday / 0.35 swing / 0.40 long-term consensus score) → no recommendation.
3. Never display precise percentages without calibration evidence; never use words like "sure", "guaranteed".
4. Show the out-of-sample hit rate and average R of the strategy next to the confidence.

## Failure modes
SHAP read as causation; calibrating on training data; reporting accuracy instead of calibration; intervals with no
coverage check; LLM-written explanations that cite drivers the model did not use; confidence inflated by correlated agents.

## References
`arxiv-1705.07874` (SHAP), `arxiv-1706.04599` (calibration), `arxiv-2107.07511` (conformal), scikit-learn calibration docs, NIST AI RMF.

## Related
[Provenance & audit](provenance-audit-and-security.md) · [Regulation](regulation-licensing-and-authorization.md) · [Monitoring](../mlops/monitoring-drift-retraining-governance.md) ·
[Signal ensembles](../quant-finance/signal-generation-and-ensembles.md) · [ML for markets](../../25-ai-ml/ml-for-markets.md)

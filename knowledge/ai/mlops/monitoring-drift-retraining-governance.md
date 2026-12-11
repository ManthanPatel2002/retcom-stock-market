---
id: ai.mlops.monitoring-drift-retraining-governance
title: Monitoring, Data and Concept Drift, Alerting, Retraining Policy, Rollback and Model Governance
domain: ai-engineering
subdomain: mlops
topics: [model-monitoring, data-drift, concept-drift, alerting, retraining, rollback, model-governance, performance-decay, psi, calibration-monitoring]
markets: [IN]
asset_classes: [multi]
tech_stack: [polars, scipy, evidently, prometheus, postgresql]
doc_type: how-to
sources: [lib-evidently, doc-prometheus, std-fed-sr11-7, std-nist-ai-rmf, book-afml]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-06-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents, performance-reviewer]
related: [data-pipelines-tracking-and-registry.md, model-serving-and-deployment.md, ../governance/explainability-calibration-uncertainty.md, ../governance/provenance-audit-and-security.md, ../../25-ai-ml/ml-for-markets.md]
tags: [psi, ks-test, feature-drift, label-drift, rolling-sharpe, hit-rate, brier, cusum, kill-switch, retrain-schedule, sr-11-7, model-inventory]
---

# Monitoring, Drift, Retraining and Governance

## Summary
Markets change, so models decay. Monitor **inputs** (data quality, feature drift), **outputs** (prediction
distribution, calibration), and **outcomes** (paper P&L after costs, hit rate, drawdown) per model version. Retrain on a
**schedule plus triggers**, but every retrained model goes through the **same gates and user approval** as a new one.
Drift detection basics are in `../../25-ai-ml/ml-for-markets.md` §6; this doc defines the operational policy.

## What to monitor
| Layer | Signals | Example threshold (tune; [Strategy]) |
|---|---|---|
| Data quality | Missing bars, stale timestamps, out-of-range values, schema changes, row counts | Any failed check → step marks data "missing", no prediction |
| Feature drift | **PSI** per feature vs training reference; KS test; mean/std shift | PSI > 0.25 = major shift, 0.1–0.25 = watch |
| Prediction drift | Share of positive signals, score distribution | Signal count outside training 5–95% band for 5 days |
| Calibration | Brier score, reliability by bucket (`../governance/explainability-calibration-uncertainty.md`) | Calibration error doubled vs validation |
| Outcome | Rolling paper expectancy (R), hit rate, max drawdown, turnover, cost share — **after costs** | Drawdown beyond agent pause rule (10% sub-account) → pause (existing rule) |
| Concept drift | Relationship change: rolling IC (rank correlation of score vs forward return), CUSUM on errors | Rolling 60-day IC < 0 with significance → review |
| Ops | Latency, failures, cost per run | Alert on job failure, missing run |

Small samples: daily-signal models produce few trades — use confidence intervals and minimum n (Retcom uses n ≥ 30
before reweighting) to avoid reacting to noise.

## Python: population stability index (PSI)
```python
import numpy as np
from numpy.typing import NDArray


def psi(
    reference: NDArray[np.float64], current: NDArray[np.float64], bins: int = 10, eps: float = 1e-6
) -> float:
    """PSI = Σ (c_i − r_i) · ln(c_i / r_i) over quantile bins of the reference distribution."""
    if reference.size == 0 or current.size == 0:
        raise ValueError("empty sample")
    edges = np.unique(np.quantile(reference, np.linspace(0, 1, bins + 1)))
    edges[0], edges[-1] = -np.inf, np.inf
    r = np.histogram(reference, edges)[0] / reference.size + eps
    c = np.histogram(current, edges)[0] / current.size + eps
    return float(np.sum((c - r) * np.log(c / r)))
```

## Alerting
Alerts must be **actionable** and few: job failed/missing, data quality failure on a used feature, PSI major shift on
top-importance features, drawdown pause triggered, calibration broken. Route to the run report ("missing data /
warnings" section) and to the user channel; log every alert with run id. Prometheus + Alertmanager-class tooling
(`doc-prometheus`) or the existing advisor report is enough at current scale.

## Retraining policy **[Strategy]**
| Model type | Schedule | Triggers | Window |
|---|---|---|---|
| GBM / linear signal models | Monthly or quarterly | Major drift on key features; rolling IC decay | Expanding or rolling (e.g. 3–5 years), purged/embargoed CV |
| Volatility models (GARCH) | Re-estimate daily/weekly (cheap) | Volatility regime change | Rolling 2–4 years |
| NLP classifiers | When label distribution or sources change | Precision drop on weekly sampled reviews | All labelled data, time-split |
| LLM prompts/models | On provider model change | Eval regression | Eval suite |
Every retrain: new version → full validation on the fixed splits → gates → shadow/paper → user approval. **Never
auto-promote.** Retraining on recent data alone can chase noise; compare against the previous version on the same
validation window.

## Rollback
One-command rollback to the previous active version (registry stage switch), logged with reason; automatic **kill
switch** for a model = pause its signals (not delete), triggered by drawdown rule or data-quality failure; the user
re-enables.

## Model governance
- **Model inventory:** every model/strategy with owner, purpose, version, data, validation results, limitations,
  approval status (SR 11-7 style model risk management, `std-fed-sr11-7`; NIST AI RMF "Govern/Map/Measure/Manage",
  `std-nist-ai-rmf`).
- **Independent validation:** the model developer (agent or person) does not approve their own model; gates in code
  + user approval; holdout read once per family.
- **Documentation:** model card + validation report + monitoring plan + known failure modes.
- **Periodic review:** quarterly review of all active models; retire models without evidence of value after costs.
- **Change log:** every change (data, features, parameters, thresholds) versioned (Retcom strategy changelog).
- Regulatory context for AI in Indian securities markets is evolving (`../governance/regulation-licensing-and-authorization.md`).

## Failure modes
Monitoring only accuracy, not P&L after costs; alert fatigue; retrain loops that overfit; silent auto-promotion;
deleting failed models (lose audit trail); drift alarms on features that do not matter.

## References
Evidently (`lib-evidently`), Prometheus, SR 11-7 (`std-fed-sr11-7`), NIST AI RMF, `book-afml`.

## Related
[Pipelines & registry](data-pipelines-tracking-and-registry.md) · [Serving](model-serving-and-deployment.md) · [Explainability & calibration](../governance/explainability-calibration-uncertainty.md) ·
[Provenance & audit](../governance/provenance-audit-and-security.md) · [ML for markets](../../25-ai-ml/ml-for-markets.md)

---
id: ai.mlops.data-pipelines-tracking-and-registry
title: Data Pipelines, Feature Stores, Data Versioning, Experiment Tracking, Model Registry and Reproducibility
domain: ai-engineering
subdomain: mlops
topics: [data-pipelines, feature-store, data-versioning, experiment-tracking, model-registry, reproducibility, ci-cd-for-ml, point-in-time-correctness]
markets: [IN, US]
asset_classes: [multi]
tech_stack: [polars, pyarrow, postgresql, mlflow, dvc, optuna, git]
doc_type: how-to
sources: [doc-mlflow3, lib-mlflow, doc-dvc, lib-optuna, lib-polars, book-afml]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-06-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents]
related: [model-serving-and-deployment.md, monitoring-drift-retraining-governance.md, ../machine-learning/validation-and-leakage.md, ../trading-systems/backtesting-engines-and-data.md, ../../23-financial-data/data-engineering.md]
tags: [etl, parquet, as-of-join, snapshot, dataset-hash, run-id, params, metrics, artifacts, model-card, lineage, seed, lockfile, github-actions]
---

# Data Pipelines, Feature Stores, Versioning, Tracking, Registry, Reproducibility

## Summary
A model result is only meaningful if anyone can **rebuild the exact dataset, features, code and parameters** that
produced it. For Retcom this means: point-in-time data (no future information), versioned datasets (hashes),
features computed by one shared code path for research and live use, every experiment logged (params, data hash, code
commit, metrics, trial count), and models promoted through a registry with explicit stages. The data engineering basics
live in `../../23-financial-data/data-engineering.md`; this doc covers the ML layer on top.

## Data pipelines
| Stage | Retcom today | Rules |
|---|---|---|
| Ingest | `hist/importers.py`, md-bulk Parquet, news pipeline, advisor CLIs | Validate schema, ranges, timestamps, missing values (untrusted data rule) |
| Store | Postgres (`hist` store, advisor tables) + Parquet | UTC timestamps; `as_of` and `ingested_at` columns; corporate-action adjusted and raw prices both kept |
| Transform | Polars (dependency), indicators in `strategies/factors.py` | Pure functions; deterministic; unit-tested |
| Serve | `bin/advisor` JSON with `snapshot_id` | Snapshots immutable |
Schedule with systemd timers/cron or GitHub Actions (current deploy plan); avoid adding an orchestrator (Airflow-class)
until there are many interdependent jobs **[Strategy]**.

## Feature stores (concept and the lightweight version)
A **feature store** keeps feature definitions, offline values (for training) and online values (for inference) in
sync, with **point-in-time (as-of) joins** so training rows only see features known at that time.
Lightweight Retcom version **[Strategy]**:
- One Python module per feature family with a version string; the same function is used in backtests and live scans
  (Retcom's strategies engine already follows this).
- Offline features materialised to Parquet partitioned by date, keyed by `(symbol, ts)`, with `feature_set_version`.
- **As-of joins** (Polars `join_asof` with `strategy="backward"`) for fundamentals (`filed_on`, not `period_end`),
  news (`first_seen`), index membership (effective date).
- A dedicated feature-store product is not needed at current scale.

## Data versioning
- **Dataset manifest** per training/backtest run: source tables, date range, universe definition, filters, row count,
  content hash (sha256 of sorted Parquet bytes or of a canonical query result), creation time.
- Tools: DVC (`doc-dvc`) versions large files alongside git; or store manifests in Postgres and keep Parquet files
  immutable with hashed names (simpler; recommended first).
- Never overwrite a dataset used in a reported result; create a new version.

## Experiment tracking
Log for every run: `run_id`, code commit (and dirty flag), dataset manifest hash, feature set version, parameters,
random seeds, CV scheme (splits from `gates.toml`), metrics per fold, **number of trials so far in this strategy
family** (needed for the deflated Sharpe ratio, `book-afml`), artefacts (plots, model files), and the person/agent.
- **MLflow 3** (3.18.1 on PyPI 2026-12-12; Apache-2.0) offers tracking, LoggedModel, registry, GenAI tracing and
  evaluation (`doc-mlflow3`). Self-hosted with a Postgres backend and local/S3-compatible artefact store.
- **Lightweight alternative:** Retcom already records backtests in its own tables (`agents/backtest.py`,
  `advisor.backtest`); extend those before adding MLflow **[Strategy]**.
- **Hyperparameter search:** Optuna (5.1.0) with a fixed budget; log every trial (trials count toward overfitting
  control); search only on the develop split.

## Model registry
| Stage | Meaning | Who moves it |
|---|---|---|
| `candidate` | Trained, evaluated on validate split | Code/agent |
| `paper` | Passed gates; runs in paper mode | **User approval** (strategy lifecycle) |
| `active` | In use for recommendations | **User approval** |
| `retired` | Replaced/rolled back; kept for audit | User |
Each registered model: id + version, training data manifest, feature set version, metrics (validate + holdout read
count), model card (purpose, inputs, limits, known failure modes), approval record. Retcom's strategy lifecycle
(`agents/lifecycle.py`) already implements this pattern for rule-based strategies; ML models should use the same
lifecycle, not a parallel one.

## Reproducibility checklist
- Pinned dependencies (`requirements.lock` — repo rule); Python version recorded.
- Seeds for numpy/torch/sklearn; deterministic algorithms where possible (GPU nondeterminism noted).
- Data snapshot + manifest hash; code commit; config file stored with the run.
- Same result on rerun (within tolerance) is a **test**, run in CI for small fixtures.
- Model files: safe formats (`safetensors`, ONNX, booster native JSON/UBJ for GBMs, `skops` for sklearn), never
  untrusted pickle.

## CI/CD for ML
- CI (GitHub Actions): lint, mypy, unit tests, leakage tests (shuffled-future features must not help), a tiny
  end-to-end train→predict fixture, data-schema tests.
- CD: model promotion is a reviewed change (registry stage + approval), not an automatic deploy; experimental models
  can never be promoted automatically (AGENT-INSTRUCTIONS rule).

## Failure modes
Features computed differently offline vs live (training/serving skew); as-of joins on the wrong date column; silently
overwritten datasets; untracked trials (inflated Sharpe); unpinned dependencies changing results; pickled models
from unknown sources.

## References
MLflow 3 docs (`doc-mlflow3`, `lib-mlflow`), DVC (`doc-dvc`), Optuna (`lib-optuna`), Polars (`lib-polars`), `book-afml`.

## Related
[Serving](model-serving-and-deployment.md) · [Monitoring & retraining](monitoring-drift-retraining-governance.md) · [Validation & leakage](../machine-learning/validation-and-leakage.md) ·
[Backtesting engines & data](../trading-systems/backtesting-engines-and-data.md) · [Data engineering](../../23-financial-data/data-engineering.md)

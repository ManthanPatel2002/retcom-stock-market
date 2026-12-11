---
id: ai.libraries.python-library-guide
title: Python Library Guide for Financial AI — 29 Libraries Compared (versions and licences checked 2026-12-12)
domain: ai-engineering
subdomain: libraries
topics: [python-libraries, numpy, pandas, polars, scipy, statsmodels, scikit-learn, xgboost, lightgbm, catboost, pytorch, transformers, pytorch-forecasting, ta-lib, pandas-ta, quantlib, vectorbt, backtrader, finrl, optuna, mlflow, langchain, langgraph, llamaindex, faiss, qdrant, chroma, pgvector, fastapi]
markets: [global]
asset_classes: [multi]
tech_stack: [python]
doc_type: comparison
sources: [lib-numpy, lib-pandas, lib-polars, lib-scipy, lib-statsmodels, lib-scikit-learn, lib-xgboost, lib-lightgbm, lib-catboost, lib-torch, lib-transformers, lib-pytorch-forecasting, lib-ta-lib, lib-pandas-ta, lib-quantlib, lib-vectorbt, lib-backtrader, lib-finrl, lib-optuna, lib-mlflow, lib-langchain, lib-langgraph, lib-llama-index-core, lib-faiss-cpu, lib-qdrant-client, lib-chromadb, lib-pgvector, lib-fastapi]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-03-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents]
related: [../frameworks/framework-selection.md, ../rag/embeddings-and-vector-databases.md, ../trading-systems/backtesting-engines-and-data.md, ../mlops/data-pipelines-tracking-and-registry.md, ../AGENT-INSTRUCTIONS.md]
tags: [versions, licences, maintenance, optional-dependencies, extras, pip-audit, lockfile, gpl, commons-clause, unmaintained, changes-often]
---

# Python Library Guide for Financial AI

> **[Changes often]** Versions = latest on PyPI on **2026-12-12**; licences from PyPI metadata/repos (registry
> `lib-*` entries). These are **options, not mandatory dependencies**. Retcom's base install today: numpy, polars,
> pyarrow, httpx, pydantic, sqlalchemy, alembic, redis, rapidfuzz, yfinance (see `pyproject.toml`). Add a library
> only when a task needs it, as an optional extra where possible, pinned in `requirements.lock`, with `pip-audit` run.

## Summary table
| Library | Version | Licence | Purpose | Retcom stance |
|---|---|---|---|---|
| NumPy | 2.5.5 | BSD-3 | Arrays, linear algebra | **In use** |
| pandas | 3.1.2 | BSD-3 | DataFrames; ecosystem standard | Optional (interop with libs that need it) |
| Polars | 2.2.0 | MIT | Fast DataFrames, lazy queries, `join_asof` | **In use — default for data work** |
| SciPy | 1.18.1 | BSD-3 | Optimisation, stats, root finding | Add when needed (IV solver, tests) |
| statsmodels | 0.15.0 | BSD-3 | ARIMA/SARIMAX, VAR/VECM, state space, tests | Add for time-series research |
| scikit-learn | 1.10.0 | BSD-3 | Classical ML, pipelines, `TimeSeriesSplit`, calibration | Add for ML phase |
| XGBoost | 3.4.1 | Apache-2.0 | Gradient boosting | One GBM library is enough **[Strategy]** |
| LightGBM | 4.7.0 | MIT | Fast GBM, large tabular data | **Preferred GBM** (speed, CPU) **[Strategy]** |
| CatBoost | 1.2.10 | Apache-2.0 | GBM with native categoricals | Alternative |
| PyTorch | 2.15.0 | BSD-3 | Deep learning | Only for DL experiments (heavy; GPU helpful) |
| HF Transformers | 5.27.1 | Apache-2.0 | Pretrained NLP models (FinBERT-class) | Only for local NLP models |
| PyTorch Forecasting | 1.8.0 | MIT | TFT, N-BEATS, DeepAR on PyTorch Lightning | Research only; neuralforecast (3.4.0, Apache-2.0) is an alternative |
| TA-Lib | 0.8.4 | BSD-2 (wrapper; C lib BSD) | 150+ indicators, fast C | Optional; needs the C library; Retcom computes its own indicators in `strategies/factors.py` |
| pandas-ta | 0.4.71b0 | MIT (check repo) | Indicators on pandas | **Maintenance uncertain** — avoid for core code |
| QuantLib | 1.44 | BSD-3 (QuantLib licence) | Pricing engines, calendars, curves | Reference/validation for option pricing |
| vectorbt | 1.2.2 | Apache-2.0 **+ Commons Clause** | Vectorised backtests | Research only; licence restricts selling |
| Backtrader | 1.9.78.123 | **GPL-3.0** | Event-driven backtests | **Unmaintained since 2023-04**; avoid for new code |
| FinRL | 0.3.7 | MIT | RL trading environments | **Experimental only**; last release 2024-04 |
| Optuna | 5.1.0 | MIT | Hyperparameter search | Add with ML phase; log trial counts |
| MLflow | 3.18.1 | Apache-2.0 | Tracking, registry, GenAI tracing/eval | Optional; own tables first |
| LangChain | 1.6.0 | MIT | LLM integrations, `create_agent`, middleware | Only if many integrations needed |
| LangGraph | 1.3.2 | MIT | Durable agent graphs, HITL | Only for durable approval workflows |
| LlamaIndex (core) | 0.14.26 | MIT | RAG ingestion/indexing | Only for document-heavy RAG |
| FAISS (cpu) | 1.16.1 | MIT | In-process ANN | Offline similarity research |
| Qdrant client | 1.20.1 | Apache-2.0 | Vector DB client | Upgrade path from pgvector |
| Chroma | 1.5.9 | Apache-2.0 | Embedded vector DB | Prototypes |
| pgvector (python) | 0.5.1 | MIT (client); PostgreSQL licence (extension) | Vectors in Postgres | **Recommended vector store** |
| FastAPI | 0.167.0 | MIT | Typed HTTP APIs | Backend repo standard; internal model services |

## By task (recommended defaults) **[Strategy]**
| Task | Default | Alternatives |
|---|---|---|
| Data wrangling | Polars | pandas (when a library requires it) |
| Statistical time series | statsmodels; `arch` (9.0.0, NCSA) for GARCH | — |
| Tabular ML | scikit-learn + LightGBM | XGBoost, CatBoost |
| Deep learning | PyTorch | — |
| Deep forecasting | neuralforecast or PyTorch Forecasting | Only after GBM/statistical baselines |
| NLP models | Transformers + sentence-transformers | Hosted LLM APIs (`../llms/`) |
| Indicators | Own code (`strategies/factors.py`) | TA-Lib for cross-checks |
| Option pricing | Own NumPy/SciPy code validated vs QuantLib | QuantLib |
| Backtesting | Own engine (`sim/*`, `backtest/*`) | vectorbt for research sweeps |
| RL | Not in production scope | FinRL/gymnasium-class tools for experiments |
| Tuning | Optuna | scikit-learn search |
| Tracking/registry | Own tables (advisor backtests, lifecycle) | MLflow |
| LLM orchestration | Provider SDK + Pydantic | LangGraph / LangChain / LlamaIndex (`../frameworks/framework-selection.md`) |
| Vector search | pgvector | Qdrant, FAISS, Chroma |
| APIs | FastAPI | — |

## Selection criteria (use for any new library)
1. Needed now for a concrete task? 2. Maintained (release in the last 12 months, active issues)? 3. Licence compatible
(GPL/Commons Clause → research only unless reviewed)? 4. Dependency weight (does it pull PyTorch/pandas)? 5. Security
(`pip-audit` clean; no pickle-based loading of untrusted files)? 6. Type hints / mypy friendliness? 7. Can it be wrapped
behind our interface so it can be replaced?

## Common mistakes
Adding pandas and Polars code paths for the same job; installing TA-Lib/PyTorch in the base image; using unmaintained
libraries (Backtrader, rank-bm25 2022, hmmlearn limited maintenance) in core paths; ignoring GPL/Commons Clause;
unpinned versions; loading pickled models/data from unknown sources.

## References
PyPI JSON metadata for each package (retrieved 2026-12-12; registry `lib-*` ids).

## Related
[Framework selection](../frameworks/framework-selection.md) · [Vector DBs](../rag/embeddings-and-vector-databases.md) · [Backtesting engines](../trading-systems/backtesting-engines-and-data.md) ·
[Pipelines & registry](../mlops/data-pipelines-tracking-and-registry.md) · [Agent instructions](../AGENT-INSTRUCTIONS.md)

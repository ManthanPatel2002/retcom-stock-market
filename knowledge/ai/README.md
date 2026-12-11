---
id: ai.meta.index
title: AI Engineering Knowledge (Part 11) — Index and Decision Guide
domain: meta
subdomain: index
topics: [index, decision-guide, financial-ai, quantitative-engineering, ai-engineering]
markets: [IN, US, global]
asset_classes: [multi]
tech_stack: [python]
doc_type: index
sources: []
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-06-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [all]
related: [AGENT-INSTRUCTIONS.md, METADATA-SCHEMA.md, sources/README.md, architecture/system-architecture.md, ../README.md]
tags: [index, start-here, which-model, which-tool, decision-tables, ai-ml, rag, llm, agents, mlops]
---

# AI Engineering Knowledge (Part 11) — Index and Decision Guide

## 1. What this is
`knowledge/ai/` extends the stock-market knowledge base (Parts 1–10, `../README.md`) with **financial AI and
quantitative engineering**: math, ML, deep learning, time series, quant methods, RL, NLP, RAG, LLM APIs, agents,
frameworks, MLOps, backtesting systems, options analytics, governance, architecture and libraries. It was added on
2026-12-12 **without moving or editing any older file**; it links to them instead of repeating them
(e.g. `../25-ai-ml/`, `../17-quant/`, `../14-derivatives/`, `../24-algo-trading/`).

- Every file has validated front matter (`METADATA-SCHEMA.md`); sources are ids in `sources/source-registry.json`.
- `stock-market/bin/kb check` validates the tree; `bin/kb catalog` writes `knowledge/catalog.json` (all ~270 files).
- Coding agents: read `AGENT-INSTRUCTIONS.md` first. All docs are `status: draft` until a human reviews them.
- Markers as elsewhere: **[Fact]** binding; **[Strategy]**/**[Opinion]** choices; **[Uncertain]**/**[Changes often]** verify before hardcoding.

## 2. Files
### Meta
- [AGENT-INSTRUCTIONS.md](AGENT-INSTRUCTIONS.md) — rules for AI coding agents (leakage, baselines, costs, safety, done criteria).
- [METADATA-SCHEMA.md](METADATA-SCHEMA.md) — front matter, catalog, chunk and source-registry schemas.
- [sources/README.md](sources/README.md) — how sources are registered, verified and licensed.

### foundations/ — math and data science
- [linear-algebra-and-optimization.md](foundations/linear-algebra-and-optimization.md) — vectors, matrices, eigen/SVD, PCA, convex optimisation, gradient methods.
- [probability-bayesian-and-information-theory.md](foundations/probability-bayesian-and-information-theory.md) — distributions, fat tails, Bayes, entropy, KL.
- [statistics-and-hypothesis-testing.md](foundations/statistics-and-hypothesis-testing.md) — tests, multiple testing, bootstrap, stationarity tests.
- [regression-and-econometrics.md](foundations/regression-and-econometrics.md) — OLS, robust errors, regularisation, panel/event-study regressions.
- [financial-math-and-risk-statistics.md](foundations/financial-math-and-risk-statistics.md) — returns, volatility, VaR/ES, drawdown, Sharpe family.

### machine-learning/
- [learning-paradigms.md](machine-learning/learning-paradigms.md) — supervised, unsupervised, semi-/self-supervised, online learning.
- [feature-engineering-and-selection.md](machine-learning/feature-engineering-and-selection.md) — financial features, scaling, selection, leakage-safe pipelines.
- [validation-and-leakage.md](machine-learning/validation-and-leakage.md) — leakage checklist, purged/embargoed walk-forward, tuning discipline.
- [linear-and-kernel-models.md](machine-learning/linear-and-kernel-models.md) — linear/logistic, ridge/lasso/elastic net, SVM, kNN.
- [tree-ensembles-and-boosting.md](machine-learning/tree-ensembles-and-boosting.md) — trees, random forest, XGBoost/LightGBM/CatBoost.
- [unsupervised-learning-and-anomaly-detection.md](machine-learning/unsupervised-learning-and-anomaly-detection.md) — clustering, PCA, isolation forest, anomaly detection.
- [regime-detection-hmm-and-bayesian.md](machine-learning/regime-detection-hmm-and-bayesian.md) — HMMs, Markov switching, Bayesian change points.

### deep-learning/
- [neural-network-fundamentals.md](deep-learning/neural-network-fundamentals.md) — MLP, training, regularisation, CNN basics.
- [sequence-models-and-transformers.md](deep-learning/sequence-models-and-transformers.md) — RNN, LSTM, GRU, attention, transformers, TCN.
- [deep-time-series-forecasting.md](deep-learning/deep-time-series-forecasting.md) — TFT, N-BEATS, N-HiTS, DeepAR, PatchTST, foundation TS models vs baselines.
- [representation-learning-autoencoders-gnn.md](deep-learning/representation-learning-autoencoders-gnn.md) — autoencoders, VAEs, GNNs for stock relationships.
- [transfer-learning-fine-tuning-lora.md](deep-learning/transfer-learning-fine-tuning-lora.md) — transfer learning, fine-tuning, LoRA/QLoRA.

### time-series/ — statistical models
- [arima-family.md](time-series/arima-family.md) — AR, MA, ARIMA, SARIMA, SARIMAX.
- [var-vecm-cointegration.md](time-series/var-vecm-cointegration.md) — VAR, VECM, Engle–Granger, Johansen, pairs.
- [garch-family.md](time-series/garch-family.md) — ARCH, GARCH, EGARCH, GJR/TGARCH.
- [state-space-kalman-bsts.md](time-series/state-space-kalman-bsts.md) — state space, Kalman filter, dynamic hedge ratios, BSTS.

### quant-finance/ — forecasting and quant methods
- [forecasting-targets-horizons-uncertainty.md](quant-finance/forecasting-targets-horizons-uncertainty.md) — what to predict, horizons, probabilistic forecasts, metrics.
- [volatility-forecasting.md](quant-finance/volatility-forecasting.md) — realised vol, HAR, GARCH, ML vol, QLIKE.
- [cross-sectional-ranking-and-factor-models.md](quant-finance/cross-sectional-ranking-and-factor-models.md) — ranking models, factor models, IC.
- [signal-generation-and-ensembles.md](quant-finance/signal-generation-and-ensembles.md) — scores → signals, thresholds, ensembles, meta-labelling.
- [portfolio-optimization-and-risk-models.md](quant-finance/portfolio-optimization-and-risk-models.md) — mean-variance, shrinkage, risk parity, HRP, Black–Litterman.

### reinforcement-learning/ — EXPERIMENTAL
- [rl-fundamentals.md](reinforcement-learning/rl-fundamentals.md) — MDPs, Q-learning, DQN, policy gradients, PPO/SAC/TD3.
- [rl-for-trading.md](reinforcement-learning/rl-for-trading.md) — why RL trading is fragile; research-only rules.

### nlp/ — financial NLP
- [financial-sentiment-and-finbert.md](nlp/financial-sentiment-and-finbert.md) — lexicons, FinBERT, LLM classification with schemas.
- [information-extraction-ner-events.md](nlp/information-extraction-ner-events.md) — NER, entity linking, event extraction (Decimal money schema).
- [filings-earnings-calls-and-summarization.md](nlp/filings-earnings-calls-and-summarization.md) — filings, transcripts, grounded summaries.
- [news-relevance-credibility-and-event-signals.md](nlp/news-relevance-credibility-and-event-signals.md) — relevance, credibility, novelty, event signals.

### rag/
- [rag-architecture.md](rag/rag-architecture.md) — components; how knowledge, market data, company docs, news, papers and user data are handled differently.
- [ingestion-parsing-chunking.md](rag/ingestion-parsing-chunking.md) — parsing, OCR, chunking strategies, metadata, incremental ingestion.
- [embeddings-and-vector-databases.md](rag/embeddings-and-vector-databases.md) — embedding models; pgvector vs Qdrant vs Chroma vs FAISS.
- [retrieval-hybrid-reranking-query.md](rag/retrieval-hybrid-reranking-query.md) — BM25, dense, hybrid + RRF, reranking, query rewriting, compression.
- [advanced-rag-graph-agentic-multihop.md](rag/advanced-rag-graph-agentic-multihop.md) — multi-hop, Graph RAG, agentic/corrective RAG.
- [rag-evaluation-grounding-observability.md](rag/rag-evaluation-grounding-observability.md) — golden set, metrics, grounding checks, traces, freshness.

### llms/
- [transformers-and-foundation-models.md](llms/transformers-and-foundation-models.md) — how LLMs work; what they should and should not do here.
- [prompting-structured-output-tool-calling.md](llms/prompting-structured-output-tool-calling.md) — prompts, structured outputs, tool calling, validation.
- [model-provider-integration.md](llms/model-provider-integration.md) — Claude, OpenAI, Gemini, DeepSeek, Hugging Face, Ollama (verified 2026-12-12).
- [provider-abstraction-routing-reliability.md](llms/provider-abstraction-routing-reliability.md) — interface, routing, fallbacks, retries, cost/latency, budgets.
- [local-inference-open-models-and-evaluation.md](llms/local-inference-open-models-and-evaluation.md) — local models, licences, LLM evaluation.

### agentic-ai/
- [agent-fundamentals.md](agentic-ai/agent-fundamentals.md) — planning, tools, memory, state; workflow vs agent.
- [orchestration-patterns.md](agentic-ai/orchestration-patterns.md) — supervisor, router, planner–executor, critic, parallel, event-driven.
- [durable-execution-hitl-evaluation-security.md](agentic-ai/durable-execution-hitl-evaluation-security.md) — checkpointing, HITL, observability, agent evals, security.

### frameworks/
- [langchain.md](frameworks/langchain.md) — LangChain v1 components, `create_agent`, middleware, testing.
- [langgraph.md](frameworks/langgraph.md) — StateGraph, checkpointers, interrupts, supervisor graphs, testing.
- [framework-selection.md](frameworks/framework-selection.md) — LangChain vs LangGraph vs LlamaIndex vs custom code.

### mlops/
- [data-pipelines-tracking-and-registry.md](mlops/data-pipelines-tracking-and-registry.md) — pipelines, feature store, versioning, tracking, registry, reproducibility.
- [model-serving-and-deployment.md](mlops/model-serving-and-deployment.md) — batch vs real-time, FastAPI, containers, shadow/rollback.
- [monitoring-drift-retraining-governance.md](mlops/monitoring-drift-retraining-governance.md) — drift (PSI), alerts, retraining policy, model governance.

### trading-systems/
- [backtesting-engines-and-data.md](trading-systems/backtesting-engines-and-data.md) — engine types, library choices, PIT data, ML backtests.
- [execution-costs-paper-and-live-safety.md](trading-systems/execution-costs-paper-and-live-safety.md) — costs, impact models, paper trading, live-safety requirements.
- [robustness-walk-forward-stress-monte-carlo.md](trading-systems/robustness-walk-forward-stress-monte-carlo.md) — walk-forward retraining, CPCV, DSR, PBO, stress, Monte Carlo.

### options-analytics/
- [pricing-greeks-and-volatility-surface.md](options-analytics/pricing-greeks-and-volatility-surface.md) — engines, robust IV, Greeks, surfaces, ML for options.
- [options-strategy-backtesting-and-risk.md](options-analytics/options-strategy-backtesting-and-risk.md) — payoff/scenario engine, options backtesting with data gaps.

### governance/
- [explainability-calibration-uncertainty.md](governance/explainability-calibration-uncertainty.md) — SHAP, calibration, conformal intervals, confidence rules.
- [provenance-audit-and-security.md](governance/provenance-audit-and-security.md) — provenance, audit log, replay, prompt-injection defence, AI security.
- [regulation-licensing-and-authorization.md](governance/regulation-licensing-and-authorization.md) — SEBI AI/ML status, data licences, DPDP, real-money controls.

### architecture/
- [system-architecture.md](architecture/system-architecture.md) — the 20 components mapped to existing modules and targets.
- [agent-integration.md](architecture/agent-integration.md) — how the 6 agents use this knowledge; supervisor validation pipeline.
- [rag-integration-plan.md](architecture/rag-integration-plan.md) — phased plan to make the KB searchable without changing agents.

### libraries/
- [python-library-guide.md](libraries/python-library-guide.md) — 29 libraries: versions, licences, purpose, Retcom stance.

## 3. Decision tables
### 3.1 Which model for which problem **[Strategy]** (always beat the baseline first)
| Problem | Baseline (must beat) | First choice | Advanced (only with evidence) | Doc |
|---|---|---|---|---|
| Next-day/next-week direction or return | Zero / historical mean; momentum rule | Regularised linear/logistic; LightGBM on engineered features | Sequence DL (LSTM/TFT/PatchTST) | `machine-learning/`, `deep-learning/deep-time-series-forecasting.md` |
| Cross-sectional stock ranking | Simple factor score (momentum/quality) | LightGBM ranking / regression on ranks | Neural ranking | `quant-finance/cross-sectional-ranking-and-factor-models.md` |
| Volatility forecast | EWMA; HAR-RV | GARCH/GJR (`arch`) | GBM on vol features; DL | `quant-finance/volatility-forecasting.md`, `time-series/garch-family.md` |
| Macro/seasonal series (e.g. volumes, flows) | Seasonal naive | SARIMAX / ETS | BSTS, N-HiTS | `time-series/` |
| Pairs / spreads | Fixed hedge ratio | Cointegration (EG/Johansen) | Kalman dynamic hedge | `time-series/var-vecm-cointegration.md`, `time-series/state-space-kalman-bsts.md` |
| Market regime | Rule thresholds (`advisor/regime.py`) | HMM / Markov switching | Bayesian change points | `machine-learning/regime-detection-hmm-and-bayesian.md` |
| Anomalies (bad data, unusual moves) | z-score / robust MAD | Isolation forest | Autoencoder | `machine-learning/unsupervised-learning-and-anomaly-detection.md` |
| News sentiment / event type | Lexicon (Loughran–McDonald) | LLM with schema or FinBERT-class | Fine-tuned encoder | `nlp/` |
| Portfolio weights | Equal weight / inverse vol | Shrinkage covariance + constraints; risk parity | HRP, Black–Litterman | `quant-finance/portfolio-optimization-and-risk-models.md` |
| Execution/sizing policy | Rules (0.5% risk) | — | RL (**experimental only**) | `reinforcement-learning/` |

### 3.2 Which LLM/agent approach
| Need | Use | Avoid |
|---|---|---|
| Extract/classify text into fields | One LLM call with structured output + validation | Free-text parsing |
| Answer from our knowledge | Retrieval (grep today; hybrid RAG later) + citations | Model memory |
| Numbers (prices, ratios, levels) | Tools/CLIs with `snapshot_id` | Text retrieval or LLM recall |
| Fixed multi-step job | Code workflow (step runner) | Free agent |
| Open-ended research | Bounded agent with read-only tools | Agents with write/order tools |
| Durable, approval-gated workflow | LangGraph or own runner with proposal table | Ad-hoc scripts |

### 3.3 Which tool/library
| Need | Default | Doc |
|---|---|---|
| DataFrames | Polars | `libraries/python-library-guide.md` |
| GBM | LightGBM | same |
| Time series stats | statsmodels + arch | `time-series/` |
| Vector store | pgvector in Postgres | `rag/embeddings-and-vector-databases.md` |
| Backtests used for decisions | Own engine (`sim/`, `backtest/`) | `trading-systems/backtesting-engines-and-data.md` |
| Framework for LLM apps | Provider SDK + Pydantic | `frameworks/framework-selection.md` |
| Tracking/registry | Own tables → MLflow if needed | `mlops/data-pipelines-tracking-and-registry.md` |

### 3.4 Validation minimums before any model influences a recommendation
Purged walk-forward on the fixed splits · costs included (`sim/charges.py`) · trial count logged + DSR · holdout read
once · paper evidence n ≥ 30 after costs · calibration checked · user approval. (`AGENT-INSTRUCTIONS.md`, `../17-quant/robustness-testing.md`.)

## 4. How agents and RAG use this tree
- Trader agents: read only the sections they need, cite paths in `knowledge_used` (see `architecture/agent-integration.md`).
- Coding agents: `AGENT-INSTRUCTIONS.md` → relevant how-to/comparison docs → existing code.
- RAG: catalog + front matter enable filters (market, asset class, domain, freshness) — `architecture/rag-integration-plan.md`.

## 5. Maintenance
- Change a doc → bump `version`, update `last_verified` if facts were re-checked, run `bin/kb check` and `bin/kb catalog`.
- New source → add to `sources/source-registry.json` first (see `sources/README.md`).
- Docs past `review_by` → re-verify (LLM/framework docs every 3–6 months).

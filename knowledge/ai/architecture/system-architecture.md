---
id: ai.architecture.system-architecture
title: Financial AI System Architecture for Retcom — 20 Components from Market Data to Retraining
domain: architecture
subdomain: architecture
topics: [system-architecture, market-data-ingestion, feature-engineering, model-training, model-registry, forecasting, signal-generation, rag, llm-gateway, agent-orchestration, risk-engine, portfolio-optimization, backtesting, paper-trading, monitoring, evaluation, audit-logging, retraining]
markets: [IN, US]
asset_classes: [multi]
tech_stack: [python, postgresql, pgvector, redis, polars, fastapi, claude-code, anthropic]
doc_type: architecture
sources: [blog-anthropic-effective-agents, doc-pgvector, doc-mlflow3, std-nist-ai-rmf, std-owasp-llm-top10]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-06-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [all]
related: [agent-integration.md, rag-integration-plan.md, ../AGENT-INSTRUCTIONS.md, ../mlops/data-pipelines-tracking-and-registry.md, ../trading-systems/backtesting-engines-and-data.md, ../governance/provenance-audit-and-security.md]
tags: [components, data-flow, current-vs-target, modules, interfaces, snapshot, batch-first, paper-only, risk-veto, human-approval]
---

# Financial AI System Architecture (Retcom)

## Summary
Retcom's AI system is a **batch-first, paper-only, human-approved** pipeline: data is ingested and validated,
features and model predictions are computed into snapshots, specialist agents form views from those snapshots and the
knowledge base, a code-based consensus and an independent risk engine decide, and every decision is logged for review,
evaluation and retraining. This doc maps the **20 components** to what exists today (module paths verified
2026-12-12 in `src/retcom_market/`) and what is planned. Each component is replaceable behind a typed interface.

## Data flow
```
[1 market data] [2 fundamentals] [3 news/filings] [4 macro/alt]
        │               │                 │               │
        └──────► validate + store (PIT, UTC, snapshot_id) ◄┘
                          │
                [5 features] ──► [6 training] ──► [7 registry] ──► [8 forecasts / scores]
                          │                                              │
   [11 knowledge base + RAG] ◄──► [12 LLM gateway]                      ▼
                          │                                   [9 signal generation]
                          ▼                                              │
                 [13 agent orchestration: leader + traders + support] ◄──┘
                          │
            [10 consensus] ──► [14 risk engine (veto)] ──► [15 portfolio / capital allocation]
                          │
          [16 backtesting] [17 paper trading] ──► [18 monitoring & evaluation]
                          │                               │
                 [19 audit log / provenance] ◄────────────┘
                          │
                 [20 retraining & strategy lifecycle (user approval)]
```

## Components
| # | Component | Responsibility | Retcom today (verified paths) | Target / notes |
|---|---|---|---|---|
| 1 | Market data ingestion | OHLCV, quotes, option chains, OI | `hist/importers.py`, `hist/prices.py`, `hist/store.py`, md-bulk Parquet, SmartAPI feed | Validation report per load; PIT index membership (gap) |
| 2 | Fundamental data | Results, ratios, shareholding | Advisor CLIs, importers | `filed_on`-based PIT tables |
| 3 | News & filings | Collection, dedup, normalisation, scoring | `news/` (connectors, `dedup.py`, `normalize.py`, `pipeline.py`, `calendar_sync.py`) | Event extraction schema (`../nlp/information-extraction-ner-events.md`) |
| 4 | Macro / global / alternative | Global cues, commodities, FX, flows | Support agents + advisor CLIs | Same snapshot rules |
| 5 | Feature engineering | Indicators, factors, regime inputs | `strategies/factors.py`, `advisor/regime.py` | Versioned feature sets; same code offline/live |
| 6 | Model training | Statistical/ML models | Not yet (rule-based strategies) | `models/` package with fold-wise training (`../mlops/`) |
| 7 | Model registry | Versions, stages, approvals | `agents/lifecycle.py`, `agents/registry.py` (strategies) | Extend lifecycle to ML models; MLflow optional |
| 8 | Forecasting / scoring | Predictions per symbol/horizon | `strategies/engine.py`, `strategies/evaluate.py` | Predictions table keyed by model version |
| 9 | Signal generation | Rules + scores → candidates with levels | `advisor/scan.py`, `strategies/live.py`, `strategies/synth.py` | ML scores as inputs to rules (`../quant-finance/signal-generation-and-ensembles.md`) |
| 10 | Consensus | Weighted votes, correlation discount, thresholds, routing | `agents/consensus.py`, `advisor/defaults/consensus.toml` | Calibrated agent strengths |
| 11 | Knowledge base + RAG | Rules, concepts, playbooks; retrieval | `knowledge/` (Markdown), agents read via Read/Grep; `knowledge/catalog.json` | Hybrid RAG tool (`rag-integration-plan.md`) |
| 12 | LLM gateway | Provider abstraction, routing, budgets | Claude Code runtime for agents | Python `StructuredLLM` interface for API features (`../llms/provider-abstraction-routing-reliability.md`) |
| 13 | Agent orchestration | Run flows, start agents, collect reports | `claude/agents/*.md`, skills, `bin/advisor run …`, guard hooks | See `agent-integration.md` |
| 14 | Risk engine | Sizing, limits, veto | `advisor/risk.py`, risk-manager agent | Unchanged authority: veto cannot be overridden |
| 15 | Portfolio / capital allocation | Per-agent capital, exposure limits | Capital allocation rules (expectancy_R×√n, bounds 0.05–0.40) | Portfolio optimisation (`../quant-finance/portfolio-optimization-and-risk-models.md`) for long-term books |
| 16 | Backtesting | Walk-forward, costs, gates | `advisor/backtest.py`, `agents/backtest.py`, `backtest/walkforward.py`, `backtest/gates.py`, `backtest/stats.py`, `sim/*` | ML out-of-fold predictions; DSR/PBO |
| 17 | Paper trading | Simulated execution per agent | `advisor/paper.py`, `sim/engine.py`, `sim/fills.py`, `sim/charges.py` | — (live trading not enabled) |
| 18 | Monitoring & evaluation | Outcomes, calibration, drift, agent evals | performance-reviewer agent, `agents/review.py`, `agents/replay.py` | Drift metrics, eval suites (`../mlops/monitoring-drift-retraining-governance.md`) |
| 19 | Audit log & provenance | Decision records, snapshots, knowledge_used | `advisor.decisions`, run records, `snapshot_id`/`as_of` | Append-only role, hash chain (`../governance/provenance-audit-and-security.md`) |
| 20 | Retraining & lifecycle | Proposals, backtests, approvals, rollback | `agents/lifecycle.py`, `advisor change propose`, strategy changelog | Scheduled retrain jobs feeding the same lifecycle |

## Cross-cutting rules
- **Snapshots everywhere:** every number used by an agent or report has `snapshot_id` + `as_of`.
- **Code decides money:** sizing, consensus, risk, costs, P&L in deterministic Python with Decimal money.
- **LLMs interpret:** text extraction, explanation, synthesis — validated, cited, bounded.
- **Human approval** for promotions, reweighting, strategy changes; paper only.
- **Fail closed:** missing/stale data → "no view" and listed in the report.
- **Security:** least privilege, secrets via env, no PII in logs/prompts (`../governance/provenance-audit-and-security.md`).

## Deployment shape
Single small VM (free tier plan) with Postgres, Redis, Python services as systemd units, scheduled jobs; batch-first
inference; optional internal FastAPI for heavier models; Claude Code agents run the advisor flows. Scale-out is not
needed at current volume.

## References
Anthropic "Building effective agents", pgvector, MLflow 3, NIST AI RMF, OWASP LLM Top 10.

## Related
[Agent integration](agent-integration.md) · [RAG integration plan](rag-integration-plan.md) · [Agent instructions](../AGENT-INSTRUCTIONS.md) ·
[Pipelines & registry](../mlops/data-pipelines-tracking-and-registry.md) · [Backtesting](../trading-systems/backtesting-engines-and-data.md) · [Provenance & security](../governance/provenance-audit-and-security.md)

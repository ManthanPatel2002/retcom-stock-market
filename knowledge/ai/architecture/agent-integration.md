---
id: ai.architecture.agent-integration
title: Integrating AI Knowledge with Retcom's Agents — Financial Advisor Supervisor and the News, Fundamental, Technical, Fundamental+Technical and Options Agents
domain: architecture
subdomain: architecture
topics: [agent-integration, supervisor-agent, specialist-agents, shared-state, routing, parallel-execution, output-validation, risk-checks, conflict-resolution, synthesis, evidence, human-in-the-loop]
markets: [IN]
asset_classes: [equity, index, options, futures]
tech_stack: [claude-code, python, postgresql]
doc_type: architecture
sources: [blog-anthropic-effective-agents, doc-langgraph-interrupts, std-owasp-llm-top10]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-06-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [financial-advisor, news-trader, fundamental-trader, technical-trader, fundtech-trader, option-trader, risk-manager, performance-reviewer]
related: [system-architecture.md, rag-integration-plan.md, ../agentic-ai/orchestration-patterns.md, ../agentic-ai/durable-execution-hitl-evaluation-security.md, ../quant-finance/signal-generation-and-ensembles.md, ../governance/explainability-calibration-uncertainty.md]
tags: [leader, traders, support-agents, agent-report, trade-candidate, context-snapshot, consensus, correlation-discount, veto, routing, knowledge_used, snapshot_id, no-blind-acceptance]
---

# Agent Integration (Retcom)

## Summary
The source of truth for the agent system is `docs/agents/ARCHITECTURE.md` (workspace) and `claude/agents/*.md`.
This doc says **how the AI knowledge in `knowledge/ai/` plugs into each agent**: which knowledge they retrieve, which
methods they may use, what they output, and how the **Financial Advisor (supervisor)** validates them. Core rule: **the
supervisor never blindly accepts a specialist's recommendation** — every view passes schema, evidence, freshness,
track-record, independence and risk checks in code.

## Agents and their AI-knowledge use
| Agent | Responsibilities | Inputs (tools) | Knowledge to retrieve (examples) | Output |
|---|---|---|---|---|
| **Financial Advisor** (leader, opus) | Run flows, start agents, consensus, capital allocation, report | Run context snapshot, agent reports, `bin/advisor` | `agentic-ai/orchestration-patterns.md`, `governance/explainability-calibration-uncertainty.md`, existing playbooks (`20-recommendation-playbooks/`) | Decisions (via consensus engine), report |
| **News Trader** | Verified filings/results/policy news → event views | `bin/news`, `bin/advisor` news/event commands | `nlp/news-relevance-credibility-and-event-signals.md`, `nlp/information-extraction-ner-events.md`, `19-events/` | AgentReport + candidates |
| **Fundamental Trader** | Scorecard, earnings quality, valuation | Fundamentals CLIs | `nlp/filings-earnings-calls-and-summarization.md`, `quant-finance/cross-sectional-ranking-and-factor-models.md`, `03-fundamental-analysis/` | AgentReport + candidates |
| **Technical Trader** | Scanner setups, regime fit, levels from scanner | `advisor scan`, regime | `quant-finance/signal-generation-and-ensembles.md`, `machine-learning/regime-detection-hmm-and-bayesian.md`, `05-technical-analysis/` | AgentReport + candidates |
| **Fundamental + Technical Trader** | Quality shortlist timed with technicals (thresholds fixed in advance) | Both | `quant-finance/cross-sectional-ranking-and-factor-models.md`, `machine-learning/validation-and-leakage.md` | AgentReport + candidates |
| **Option Trader** | Defined-risk structures by premium, liquidity, max loss | Option chain, payoff/margin tools | `options-analytics/*`, `quant-finance/volatility-forecasting.md`, `14-derivatives/` | AgentReport + structures |
Support agents (global-markets, commodity-fx, money-flows) feed the shared context snapshot; the **risk-manager**
holds a veto; the **performance-reviewer** evaluates outcomes and calibration.

## Shared state
- **Context snapshot** per run (regime, global cues, flows, events) written once and read by all traders
  (`advisor context show --run`), so agents do not re-fetch or disagree on facts.
- Agent outputs are **typed records** (AgentReport, trade-candidate schemas) stored in the DB by run id; agents never
  read each other's free text.

## Routing and parallel execution
- Run type decides which agents start; regime decides allowed styles; event mode (high-impact events) restricts new
  ideas (existing rules).
- Traders run **in parallel** (one message), each with a timeout; a missing report = no view.
- Routing rule example: a bearish swing view may be routed to the Option Trader as a defined-risk structure.

## Supervisor validation pipeline (code, in order)
1. **Schema:** report and candidates validate (no extra fields); levels equal scanner output (`snapshot_id` match).
2. **Evidence:** `knowledge_used` lists real KB paths; every number refers to a snapshot; claims of "verified news"
   have a source id.
3. **Freshness:** inputs within freshness limits; otherwise the view is dropped or down-weighted.
4. **Method checks:** a trader using an ML score must cite the model version and its validation record; experimental
   models are informational only (cannot drive a candidate) **[Strategy]**.
5. **Track record weighting:** weights from out-of-sample paper expectancy (R) × √n, shrunk for n < 30, bounded
   0.05–0.40, max change ±0.05/week.
6. **Independence:** correlation discount ×0.8 for Technical + F+T agreement, and News + Fundamental agreement on
   results days.
7. **Consensus score** S = Σ w·s / Σ w against thresholds (0.30 intraday / 0.35 swing / 0.40 long-term); opposite
   strong views → no trade or half size; never a majority vote.
8. **Risk engine:** sizing (0.5% risk of the agent sub-account), limits, event filter → veto is final.
9. **Synthesis:** the leader writes the report from the decision record (rule hits, votes, vetoes, missing data),
   not from memory.

## Conflict resolution
| Conflict | Resolution |
|---|---|
| Opposite views, both strong | No trade or half size (rule); explain both in the report |
| One agent has stale data | Drop that view; list in "missing data" |
| Strong view, weak track record | Weight limits apply; cannot dominate |
| Agent claims news the News Trader did not verify | Treat as unverified; no event-based view |
| Risk veto vs high consensus | Veto wins; logged |

## Evidence and human-in-the-loop
- Every recommendation shows: drivers, evidence (snapshots, knowledge), strategy record, risk numbers, what invalidates it.
- The user approves strategy changes, promotions, reweighting; agents propose only (`advisor change propose`).
- Durable workflows with approval pauses can use a framework (LangGraph interrupts) or the existing proposal table
  (`../agentic-ai/durable-execution-hitl-evaluation-security.md`).

## How to add an AI method to an agent (procedure)
1. Write/locate the knowledge doc; check its markers and `review_by`.
2. Implement the method as a tested module + CLI output with `snapshot_id` (agents call CLIs, not Python directly).
3. Backtest under the gates; paper run as experimental (informational only).
4. Propose promotion with evidence; user approves; update the agent's `.md` to cite the new knowledge path.

## References
`docs/agents/ARCHITECTURE.md` (internal), Anthropic "Building effective agents", LangGraph interrupts, OWASP LLM Top 10.

## Related
[System architecture](system-architecture.md) · [RAG integration plan](rag-integration-plan.md) · [Orchestration patterns](../agentic-ai/orchestration-patterns.md) ·
[Durable execution & HITL](../agentic-ai/durable-execution-hitl-evaluation-security.md) · [Signal ensembles](../quant-finance/signal-generation-and-ensembles.md) · [Explainability](../governance/explainability-calibration-uncertainty.md)

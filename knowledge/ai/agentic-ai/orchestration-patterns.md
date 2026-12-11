---
id: ai.agentic-ai.orchestration-patterns
title: Multi-agent Orchestration Patterns — Supervisor, Router, Planner-Executor, Reflection, Critic-Evaluator, Sequential, Parallel and Event-driven Workflows
domain: ai-engineering
subdomain: agentic-ai
topics: [multi-agent-orchestration, supervisor-architecture, router-architecture, planner-executor, reflection, critic-evaluator, sequential-workflows, parallel-workflows, event-driven-workflows, consensus]
markets: [global, IN]
asset_classes: [multi]
tech_stack: [claude-code, langgraph, postgresql, redis]
doc_type: architecture
sources: [blog-anthropic-effective-agents, arxiv-2303.11366, arxiv-2210.03629, doc-langgraph-interrupts]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-06-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents, financial-advisor]
related: [agent-fundamentals.md, durable-execution-hitl-evaluation-security.md, ../architecture/agent-integration.md, ../frameworks/langgraph.md, ../quant-finance/signal-generation-and-ensembles.md]
tags: [supervisor, orchestrator-workers, routing, fan-out, fan-in, map-reduce, evaluator-optimizer, debate, voting, event-bus, scheduler]
---

# Multi-agent Orchestration Patterns

## Summary
Patterns differ in **who decides the next step** (code vs model) and **how results are combined**. Retcom already uses
a **supervisor (leader) + parallel specialists + code-based consensus + independent risk veto** design
(`docs/agents/ARCHITECTURE.md`). This doc names the patterns, when each fits, and the rules that keep multi-agent
systems reliable — above all: **the supervisor must validate, not just aggregate**.

## Patterns
| Pattern | Flow | Use when | Retcom example |
|---|---|---|---|
| **Sequential (prompt chaining)** | A → B → C with checks between | Fixed steps, each depends on the last | news-check → regime → traders → consensus → risk → report |
| **Router** | Classifier picks one handler | Distinct input types | Run type → which traders/support agents start; user question → KB vs data tool |
| **Parallel (fan-out/fan-in)** | Independent workers, then aggregate | Independent analyses | 5 traders in one message; support agents in parallel |
| **Supervisor / orchestrator–workers** | A lead agent assigns sub-tasks dynamically and synthesises | Sub-tasks not known in advance | Leader skipping traders by regime, routing a bearish swing view to the option trader |
| **Planner–executor** | Planner writes a plan; executor runs steps; replans on failure | Long multi-step tasks | Weekly improvement mode (proposal → backtest → gates) |
| **Reflection** | Agent critiques and revises its own output | Quality-sensitive text | Report drafting with a checklist pass |
| **Critic / evaluator–optimizer** | Separate evaluator scores output; generator revises until it passes | Clear criteria exist | Risk-manager veto; schema/levels validation in code |
| **Voting / debate** | Several agents answer; combine | Reduce variance on judgments | Consensus engine (weighted, correlation-discounted — **never a majority vote**) |
| **Event-driven** | Events (news alert, price trigger, schedule) start flows via a queue | Reactive systems | Event runs (`advisor run start --type event`), timers for scheduled runs |

## Supervisor rules (must not blindly accept specialists) **[Strategy — Retcom policy]**
1. **Schema validation:** every specialist output is a typed report; invalid → rejected, not "interpreted".
2. **Evidence check:** each view cites `snapshot_id`s and `knowledge_used`; missing evidence lowers strength or drops
   the view.
3. **Data freshness:** stale inputs (`data_freshness.ok = false`) → reduced weight or no view.
4. **Track record:** weights come from each agent's out-of-sample paper results after costs (agent reweighting), not
   from self-reported confidence.
5. **Uncertainty:** low-strength or conflicting views → no trade below thresholds; opposite strong views → no trade or
   half size (consensus rules).
6. **Independence:** correlated specialists (shared features) are discounted.
7. **Hard constraints outside the supervisor:** risk engine veto, event mode, regime-allowed styles — enforced in code.
8. **Explain:** every decision records votes, weights, rule hits and the final call (`advisor.decisions`).

## Design rules
- Prefer **code-orchestrated** flows for anything with money impact; use model-directed orchestration inside bounded steps.
- Give each agent a **narrow role, minimal tools, and its own output schema**.
- **Shared state via a store** (DB context snapshot), not by agents reading each other's free text.
- **Bound everything:** step budgets, timeouts, token budgets per agent and per run.
- **Fail closed:** a missing or failed specialist means "no view", never a guessed view.
- Sub-agents cannot start sub-agents in Claude Code (Retcom works around this with leader-started support agents and
  shared context snapshots).

## Python: parallel fan-out with timeouts and fail-closed aggregation (asyncio sketch)
```python
import asyncio
from collections.abc import Awaitable, Callable


async def fan_out(
    workers: dict[str, Callable[[], Awaitable[dict]]], timeout_s: float
) -> dict[str, dict | None]:
    async def guarded(name: str, fn: Callable[[], Awaitable[dict]]) -> tuple[str, dict | None]:
        try:
            return name, await asyncio.wait_for(fn(), timeout_s)
        except Exception:  # logged by the caller; a failed worker = no view
            return name, None

    results = await asyncio.gather(*(guarded(n, f) for n, f in workers.items()))
    return dict(results)
```

## Failure modes
Supervisor rubber-stamping; majority votes of correlated agents; agents talking to each other in free text (error
amplification); cascading retries; no per-agent accountability (Retcom tracks books per agent); deadlocks in
event-driven flows (use idempotent consumers and dead-letter queues).

## References
`blog-anthropic-effective-agents` (workflows: prompt chaining, routing, parallelisation, orchestrator–workers,
evaluator–optimizer), `arxiv-2303.11366`, `arxiv-2210.03629`, LangGraph docs.

## Related
[Agent fundamentals](agent-fundamentals.md) · [Durable execution & HITL](durable-execution-hitl-evaluation-security.md) · [Agent integration](../architecture/agent-integration.md) ·
[LangGraph](../frameworks/langgraph.md) · [Signal ensembles](../quant-finance/signal-generation-and-ensembles.md)

---
id: ai.frameworks.langgraph
title: LangGraph Integration Guide — StateGraph, Nodes, Edges, Conditional Routing, Checkpointing, Persistence, Interrupts, Human Approval, Supervisor and Multi-agent Workflows, Testing
domain: ai-engineering
subdomain: frameworks
topics: [langgraph, stategraph, nodes, edges, conditional-routing, checkpointing, persistence, interrupts, human-approval, supervisor-agents, multi-agent-workflows, tool-execution, error-recovery, testing]
markets: [global]
asset_classes: [multi]
tech_stack: [langgraph, langgraph-checkpoint-postgres, postgresql, pydantic]
doc_type: how-to
sources: [lib-langgraph, lib-langgraph-checkpoint-postgres, doc-langgraph-interrupts, doc-langgraph-persistence, doc-langchain-v1]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-03-12
version: 1.0.0
license: internal
reliability: medium
status: draft
agents: [coding-agents]
related: [langchain.md, framework-selection.md, ../agentic-ai/orchestration-patterns.md, ../agentic-ai/durable-execution-hitl-evaluation-security.md, ../architecture/agent-integration.md]
tags: [stategraph, typeddict, reducer, add_conditional_edges, send, command, interrupt, thread_id, inmemorysaver, postgressaver, time-travel, subgraph, changes-often]
---

# LangGraph Integration Guide

> **[Changes often]** langgraph 1.3.2 and langgraph-checkpoint-postgres 3.3.0 were the latest PyPI releases on
> 2026-12-12 (MIT). Interrupt and persistence details below were read from the official docs that day
> (`doc-langgraph-interrupts`, `doc-langgraph-persistence`). Re-check before coding.

## Summary
LangGraph models a workflow as a **graph of nodes** (Python functions) over a **typed shared state**, with **edges**
(fixed or conditional), **checkpointing** of state after each step per `thread_id`, **interrupts** for human approval,
and streaming. It fits **durable, branching, multi-agent workflows** where you want framework-managed persistence and
resume. It is not required: Retcom's current flow is orchestrated by Claude Code skills + the advisor CLI + DB records.

## Core concepts
- **State:** a TypedDict (or other supported schema) shared by nodes; fields can have **reducers** (e.g. append to a
  list) so parallel nodes merge updates deterministically.
- **Nodes:** `def node(state) -> dict` returns a partial state update. Keep nodes small and side-effect-aware.
- **Edges:** `add_edge(a, b)`; **conditional edges** `add_conditional_edges(a, router_fn, {...})` route by state.
- **Parallelism:** multiple outgoing edges run nodes in parallel (fan-out); the `Send` API supports dynamic fan-out
  (map-reduce) — check current docs.
- **`Command`:** a node can return a `Command` to update state and choose the next node (goto) in one step; also used to
  **resume** after an interrupt.
- **Checkpointer:** saves state after every step per `thread_id` → resume after crash, time travel, HITL.
  `InMemorySaver` (tests), `SqliteSaver`, `PostgresSaver` (`from langgraph.checkpoint.postgres import PostgresSaver`,
  package `langgraph-checkpoint-postgres`; call `.setup()` once to create tables).
- **Interrupts:** `interrupt(payload)` inside a node pauses the graph and returns the payload to the caller; resume with
  `graph.invoke(Command(resume=value), config)` on the same `thread_id`.

## Interrupt rules (from the official docs, 2026-12-12)
1. A checkpointer is required; resume with the **same `thread_id`**.
2. On resume the **node restarts from its beginning** — code before `interrupt()` runs again → put side effects after
   it or make them idempotent.
3. Do **not** wrap `interrupt()` in a broad `try/except` (it works by raising).
4. Keep the **order of interrupts fixed** inside a node (resume values match by index).
5. Pass only JSON-serialisable payloads.
6. With `invoke(..., version="v2")` interrupts appear on `result.interrupts`; otherwise under `result["__interrupt__"]`.

## Example: approval-gated strategy-change workflow (illustrative)
```python
from typing import TypedDict
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt


class ChangeState(TypedDict, total=False):
    strategy_id: str
    proposal: dict
    backtest: dict
    gates_passed: bool
    approved: bool


def run_backtest(state: ChangeState) -> ChangeState:
    return {
        "backtest": backtest_service.run(state["strategy_id"], state["proposal"])
    }  # idempotent by proposal hash


def check_gates(state: ChangeState) -> ChangeState:
    return {"gates_passed": gates_service.evaluate(state["backtest"])}


def ask_user(state: ChangeState) -> ChangeState:
    decision = interrupt(
        {"strategy_id": state["strategy_id"], "metrics": state["backtest"]["summary"]}
    )
    return {"approved": bool(decision)}  # side effects (activation) happen in a later node


def activate(state: ChangeState) -> ChangeState:
    lifecycle_service.activate_new_version(
        state["strategy_id"], state["proposal"]
    )  # audited, reversible
    return {}


builder = StateGraph(ChangeState)
for name, fn in [
    ("backtest", run_backtest),
    ("gates", check_gates),
    ("ask_user", ask_user),
    ("activate", activate),
]:
    builder.add_node(name, fn)
builder.add_edge(START, "backtest")
builder.add_edge("backtest", "gates")
builder.add_conditional_edges("gates", lambda s: "ask_user" if s["gates_passed"] else END)
builder.add_conditional_edges("ask_user", lambda s: "activate" if s["approved"] else END)
builder.add_edge("activate", END)
graph = builder.compile(checkpointer=InMemorySaver())  # PostgresSaver in production

cfg = {"configurable": {"thread_id": "change-tech_breakout-v3"}}
first = graph.invoke({"strategy_id": "tech_breakout", "proposal": {...}}, cfg, version="v2")
# ... show first.interrupts to the user; later, on the user's decision:
graph.invoke(Command(resume=True), cfg, version="v2")
```
Production persistence (per docs): `checkpointer = PostgresSaver.from_conn_string(DB_URI); checkpointer.setup()` — in
some versions `from_conn_string` is a context manager (`with PostgresSaver.from_conn_string(...) as cp:`); check the
installed version. Use a dedicated schema/role with least privilege; connection string from env.

## Supervisor and multi-agent workflows
- **Supervisor node** routes to specialist nodes (conditional edges), collects their typed outputs in state (list
  reducer), then a **code** node aggregates (consensus) and a **risk** node vetoes. Specialists = nodes calling an LLM
  with their own tools and schema; or **subgraphs** for complex specialists.
- LangChain v1's `create_agent` gives a prebuilt tool-calling agent that can be used as a node.
- Keep money-impacting logic in plain Python nodes (deterministic, tested), not in LLM nodes.

## Error recovery
Per-node retry policies (check current API for retry configuration); catch domain errors and write them to state
(`errors` list) so the graph can route to a fallback or END with a clear status; resume failed threads from the last
checkpoint after fixing the cause; bound recursion/step limits.

## Testing
- Unit-test node functions directly (plain functions over dicts).
- Graph tests with `InMemorySaver`: run to an interrupt, assert the payload, resume, assert final state.
- Determinism: stub LLM nodes with fixtures; assert routing decisions for each branch.
- Persistence test against a disposable Postgres (CI service container) for the checkpointer.

## When to choose / not
Choose when you need durable multi-step workflows with branching, HITL pauses and resume, and you accept the
dependency. Do not choose for a linear daily job or single LLM calls — plain Python + DB status rows is simpler.
See `framework-selection.md`.

## References
LangGraph docs (interrupts, persistence), PyPI `langgraph` 1.3.2, `langgraph-checkpoint-postgres` 3.3.0, LangChain v1 notes.

## Related
[LangChain](langchain.md) · [Framework selection](framework-selection.md) · [Orchestration patterns](../agentic-ai/orchestration-patterns.md) ·
[Durable execution & HITL](../agentic-ai/durable-execution-hitl-evaluation-security.md) · [Agent integration](../architecture/agent-integration.md)

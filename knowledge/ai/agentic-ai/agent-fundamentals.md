---
id: ai.agentic-ai.agent-fundamentals
title: AI Agent Fundamentals — Planning, Reasoning, Tool Use, Memory and State Management
domain: ai-engineering
subdomain: agentic-ai
topics: [ai-agents, planning, reasoning, tool-use, memory, state-management, react, context-management, workflows-vs-agents]
markets: [global]
asset_classes: [multi]
tech_stack: [anthropic, claude-code, langgraph, pydantic, postgresql]
doc_type: concept
sources: [blog-anthropic-effective-agents, arxiv-2210.03629, arxiv-2303.11366, doc-claude-tool-use, doc-langgraph-persistence]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-06-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents, financial-advisor]
related: [orchestration-patterns.md, durable-execution-hitl-evaluation-security.md, ../architecture/agent-integration.md, ../frameworks/langgraph.md, ../llms/prompting-structured-output-tool-calling.md]
tags: [agent-loop, augmented-llm, workflow, autonomy, scratchpad, short-term-memory, long-term-memory, shared-state, run-id, snapshot]
---

# AI Agent Fundamentals

## Summary
An **agent** is an LLM that runs in a loop, decides which **tools** to call, observes results, and continues until a
goal is met. A **workflow** is a fixed, code-defined sequence of LLM calls and tools. Anthropic's guidance
(`blog-anthropic-effective-agents`) is the right default: **use the simplest pattern that works** — single calls and
workflows first; agents only when the path cannot be specified in advance. Retcom's advisor is a **hybrid**: a
code-defined run flow (news-check → regime → support agents → traders → consensus engine → risk → submit → report)
with LLM agents inside steps, and all decisions with money consequences made by **code** (consensus, risk, gates).

## Building blocks
| Block | Meaning | Retcom implementation |
|---|---|---|
| **Augmented LLM** | Model + tools + retrieval + memory | Claude Code agents with `Read/Grep/Bash` limited to `bin/advisor` and `bin/news` CLIs |
| **Planning** | Decompose goal into steps | Mostly fixed by the run type (skill procedures); agents plan only within their step |
| **Reasoning** | Think before acting (ReAct interleaves reasoning and actions, `arxiv-2210.03629`) | Model's built-in thinking; outputs are structured reports, not free reasoning |
| **Tool use** | Typed actions with validated inputs | Advisor CLI commands print JSON with `snapshot_id`/`as_of` |
| **Short-term memory / state** | What the agent knows in this run | Run context snapshot (`advisor context show --run`), the conversation |
| **Long-term memory** | Persisted knowledge across runs | Knowledge base, DB records (reports, decisions, outcomes), strategy changelog |
| **Reflection** | Critique own output and retry (Reflexion, `arxiv-2303.11366`) | Weekly improvement mode + performance-reviewer (evidence-based, logged) |
| **Guardrails** | Hard constraints outside the model | Hooks (`advisor_guard.py`), risk engine veto, no order tools |

## State management principles
1. **Single source of truth outside the model:** run state in the DB keyed by `run_id` (Retcom does this); the model's
   context is a view, not the record.
2. **Structured state, not chat history:** typed objects (AgentReport, candidates, decisions) validated on write.
3. **Immutability of evidence:** snapshots (`snapshot_id`) are never edited; derived results reference them.
4. **Idempotent steps:** re-running a step with the same inputs yields the same records (or is detected as duplicate).
5. **Context hygiene:** pass agents only what they need (their horizon, symbols, context snapshot) — less context = fewer
   errors and lower cost.

## Memory types
- **Working memory:** current conversation/context window (bounded; compaction or summarisation for long runs).
- **Episodic:** past runs and outcomes (queried from DB by the performance-reviewer).
- **Semantic:** the knowledge base (retrieved by file/section or RAG).
- **Procedural:** skills (`claude/skills/*`) — the "how to do it" for each step.
Write-back to long-term memory must be **controlled**: agents propose (strategy changes, knowledge additions), humans
approve. No agent silently edits strategies or knowledge (current Retcom rule).

## When to use an agent vs a workflow
| Use a workflow (code-defined) | Use an agent (model-directed) |
|---|---|
| Steps known in advance (daily run flow) | Open-ended research (why did this strategy underperform?) |
| Money-impacting decisions | Exploring filings for red flags with unknown structure |
| Strict latency/cost limits | Complex multi-source synthesis |
| Must be auditable step by step | Tolerates variation; output reviewed by code/humans |

## Python: minimal bounded agent loop (provider-agnostic sketch)
```python
from collections.abc import Callable
from typing import Any


def run_agent(
    step: Callable[[list[dict[str, Any]]], dict[str, Any]],
    tools: dict[str, Callable[[dict[str, Any]], dict[str, Any]]],
    messages: list[dict[str, Any]],
    max_steps: int = 8,
) -> dict[str, Any]:
    """step() returns {"type": "final", "output": ...} or {"type": "tool", "name": ..., "args": ...}."""
    for _ in range(max_steps):
        action = step(messages)
        if action["type"] == "final":
            return action["output"]
        fn = tools.get(action["name"])
        result = (
            {"error": "unknown tool"} if fn is None else fn(action["args"])
        )  # tools validate their own args
        messages.append({"role": "tool", "name": action["name"], "content": result})
    raise RuntimeError(
        "step budget exhausted"
    )  # surfaced as a failed step, never a silent partial answer
```

## Failure modes
Unbounded loops and cost; agents with write/execute tools beyond their role; state only in the conversation (lost on
crash); agents re-deriving numbers instead of calling tools; prompt injection via tool results; over-agentic designs
where a workflow would be more reliable.

## References
`blog-anthropic-effective-agents`, `arxiv-2210.03629` (ReAct), `arxiv-2303.11366` (Reflexion), Claude tool use docs, LangGraph persistence docs.

## Related
[Orchestration patterns](orchestration-patterns.md) · [Durable execution, HITL, eval, security](durable-execution-hitl-evaluation-security.md) ·
[Agent integration (Retcom)](../architecture/agent-integration.md) · [LangGraph](../frameworks/langgraph.md) · [Tools & structured output](../llms/prompting-structured-output-tool-calling.md)

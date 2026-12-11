---
id: ai.frameworks.framework-selection
title: Choosing LangChain, LangGraph, LlamaIndex, Custom Python Workflows, or a Combination
domain: ai-engineering
subdomain: frameworks
topics: [framework-selection, langchain, langgraph, llamaindex, custom-workflows, claude-agent-sdk, managed-agents, complexity]
markets: [global]
asset_classes: [multi]
tech_stack: [langchain, langgraph, llama-index-core, anthropic, claude-code]
doc_type: comparison
sources: [lib-langchain, lib-langgraph, lib-llama-index-core, doc-llamaindex-workflows, doc-langchain-v1, blog-anthropic-effective-agents]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-06-12
version: 1.0.0
license: internal
reliability: medium
status: draft
agents: [coding-agents]
related: [langchain.md, langgraph.md, ../agentic-ai/orchestration-patterns.md, ../architecture/system-architecture.md, ../libraries/python-library-guide.md]
tags: [decision-matrix, build-vs-buy, abstraction-cost, dependency-weight, llamaindex-workflows, rag-framework, avoid-complexity]
---

# Framework Selection

## Summary
**Default for Retcom: custom Python (provider SDK + Pydantic + our DB) for LLM features, and keep the existing
Claude Code agent system for the advisor.** Add **LangGraph** only for new durable, branching, human-approval workflows
that would otherwise need a hand-built step runner; add **LlamaIndex** only if a document-heavy RAG feature needs its
loaders/indexes; use **LangChain** components only where an integration saves real work. Avoid stacking frameworks
**[Strategy]** — each adds API churn, dependency weight and debugging layers (`blog-anthropic-effective-agents`
recommends starting with direct API calls).

## Comparison (versions on PyPI 2026-12-12)
| Option | What it is | Strengths | Weaknesses | Choose when |
|---|---|---|---|---|
| **Custom Python** | SDK calls, Pydantic schemas, our step runner + DB | Full control, minimal deps, easy to test, provider features available immediately | We build persistence/retries/tracing ourselves | Single/few providers, clear steps, strict audit (most Retcom tasks) |
| **LangChain 1.6.0** | Integrations + `create_agent` + middleware | Many providers/stores; quick prototypes | API churn (v1 rewrite), abstraction layers | Many integrations needed quickly |
| **LangGraph 1.3.2** | Stateful graph runtime with checkpointing, interrupts, streaming | Durable execution, HITL, branching, multi-agent | Learning curve; framework-managed state | Long-running, resumable, approval-gated workflows |
| **LlamaIndex** (core 0.14.26; Workflows package separate) | RAG-centric: loaders, node parsers, indexes, query engines; event-driven Workflows | Strong document ingestion & retrieval abstractions | Overlaps with our own RAG plan; version churn | Document-heavy RAG over many formats |
| **Claude Code agents (current)** | Agents defined in `claude/agents/*.md`, skills, hooks, run by Claude Code | Already built, guarded by hooks, matches team workflow | Tied to Claude Code runtime; sub-agents cannot spawn sub-agents | The advisor's daily runs (keep) |
| Claude Agent SDK | Claude Code harness as a library | Built-in tools, hooks, subagents in our own process | Separate product; evaluate if we need programmatic control of the advisor runs | Running the advisor headless from Python |
| Managed agent platforms | Provider-hosted agent loops/sandboxes | No harness to host | Data leaves our infra; beta features; cost | Not for portfolio/user data without review |

## Decision procedure
1. Can a single LLM call with structured output do it? → custom Python.
2. Is it a fixed sequence of steps? → custom Python step runner (DB status rows, idempotent steps).
3. Does it need resume-after-crash, branching, and human pauses over hours/days? → LangGraph (or our runner if simple).
4. Does it need many document formats and RAG plumbing quickly? → LlamaIndex components, wrapped behind our interface.
5. Does it need many providers/vector stores interchangeably? → LangChain integrations, wrapped.
6. Never put risk, consensus, costs, or gates inside framework abstractions — they stay in tested domain modules.

## Integration rules if a framework is adopted
- Wrap it behind our own interface (`search_knowledge`, `StructuredLLM`) so it can be replaced.
- Pin versions; run `pip-audit`; add to `requirements.lock`; review licence (all MIT at the versions above).
- Keep tests framework-agnostic at the domain level.
- Document the decision in `docs/DECISIONS.md` (repo rule: read before changing an established approach).

## References
PyPI metadata for `langchain`, `langgraph`, `llama-index-core` (2026-12-12), LangChain v1 notes, LlamaIndex Workflows
docs (`doc-llamaindex-workflows`), `blog-anthropic-effective-agents`.

## Related
[LangChain](langchain.md) · [LangGraph](langgraph.md) · [Orchestration](../agentic-ai/orchestration-patterns.md) ·
[System architecture](../architecture/system-architecture.md) · [Library guide](../libraries/python-library-guide.md)

---
id: ai.frameworks.langchain
title: LangChain (v1) Integration Guide — Models, Embeddings, Prompts, Tools, Structured Output, Retrievers, Loaders, Splitters, Agents and Middleware
domain: ai-engineering
subdomain: frameworks
topics: [langchain, chat-models, embeddings, prompts, tools, structured-output, retrievers, document-loaders, text-splitters, chains, create-agent, middleware, testing]
markets: [global]
asset_classes: [multi]
tech_stack: [langchain, langgraph, pydantic]
doc_type: how-to
sources: [lib-langchain, doc-langchain-v1, lib-langgraph]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-03-12
version: 1.0.0
license: internal
reliability: medium
status: draft
agents: [coding-agents]
related: [langgraph.md, framework-selection.md, ../llms/provider-abstraction-routing-reliability.md, ../rag/retrieval-hybrid-reranking-query.md]
tags: [langchain-v1, init_chat_model, with_structured_output, tool-decorator, create_agent, middleware, lcel, runnable, partner-packages, changes-often]
---

# LangChain (v1) Integration Guide

> **[Changes often]** LangChain 1.6.0 was the latest PyPI release on 2026-12-12 (MIT). LangChain changed its APIs
> substantially at v1.0 (agents moved to `langchain.agents.create_agent`, middleware introduced; older chains/agents
> moved to legacy packages). Verify every import against the current docs (`doc-langchain-v1`) and the installed version.

## Summary
LangChain provides **provider-neutral interfaces** (chat models, embeddings, tools, retrievers, document loaders, text
splitters) and, since v1, a **`create_agent`** API built on LangGraph with **middleware** hooks (e.g. summarisation,
PII handling, human-in-the-loop). It is useful when you want many integrations quickly; it adds dependency weight and
abstraction churn. Retcom does not use it today; see `framework-selection.md` before adopting it.

## Building blocks (v1)
| Block | Purpose | Notes |
|---|---|---|
| Chat models | Common `invoke/stream/batch` interface; provider packages (`langchain-anthropic`, `langchain-openai`, `langchain-google-genai`, `langchain-ollama`, …) | `init_chat_model("<provider>:<model-id>")` creates a model from a string; keep model ids in config. |
| Structured output | `model.with_structured_output(PydanticModel)` | Uses provider-native structured output/tool calling where available; still validate business rules. |
| Prompts | Prompt templates / message lists | Plain f-strings + versioned files are often enough. |
| Tools | `@tool` decorator from typed Python functions (docstring → description, type hints → schema) | Keep tool functions pure wrappers over our services; validate inputs. |
| Embeddings | Common interface for embedding providers | Pin model/version (`../rag/embeddings-and-vector-databases.md`). |
| Document loaders / text splitters | Load PDFs/HTML/Markdown; split text (recursive, Markdown-header splitters) | For our Markdown KB, our own heading chunker is simpler and deterministic. |
| Retrievers / vector stores | Uniform retriever interface over many stores (incl. PGVector) | Hybrid fusion/reranking may need custom code anyway. |
| Runnables (LCEL) | Composition (`prompt | model | parser`) | Still available; for multi-step control flow prefer LangGraph or plain Python. |
| **Agents** | `from langchain.agents import create_agent` — model + tools + system prompt (+ middleware), runs on LangGraph | Replaces `langgraph.prebuilt.create_react_agent`. State schemas: TypedDict (per migration guide). |
| **Middleware** | Hooks before/after model calls and tools (summarisation, PII redaction, HITL approval, retries, limits) | Prebuilt middleware exists; check names in the docs. |

## Example (illustrative — verify imports for the installed version)
```python
from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from langchain.tools import tool


@tool
def get_regime(run_id: str) -> dict:
    """Return the market regime snapshot for an advisor run (read-only)."""
    return advisor_client.regime(run_id)  # our typed service wrapper; validates run_id


model = init_chat_model(f"anthropic:{settings.llm_agent_model}")  # model id from config
agent = create_agent(
    model=model,
    tools=[get_regime],
    system_prompt="You explain the regime. Use only tool results. Never give trade levels.",
)
result = agent.invoke(
    {"messages": [{"role": "user", "content": "Explain today's regime for run r-123"}]}
)
```

## Testing
- Unit-test tools as plain functions (they are our code).
- Use fake/stub chat models (LangChain provides fake model classes for tests — check current names) or our own
  provider fake, with recorded fixtures for structured outputs.
- Contract tests against a real provider behind a flag.
- Snapshot the full trace of an agent run on fixed inputs and assert on tool calls and final structure, not on exact text.

## Error recovery
Rely on one retry layer (provider SDK or middleware, not both); convert tool exceptions into tool error messages;
bound agent steps (recursion/step limits); catch and classify provider errors (`../llms/provider-abstraction-routing-reliability.md`).

## Strengths / weaknesses
- **Strengths:** many integrations, standard interfaces, fast prototyping, agent middleware, good LangGraph integration.
- **Weaknesses:** frequent API changes (v0 → v1 migration), deep abstractions that hide provider features, large
  dependency tree, harder debugging; provider-native features (e.g. Claude citations, prompt caching controls, effort)
  may lag or need pass-through parameters.

## When to choose
Choose LangChain when you need several providers/vector stores quickly and accept the dependency; avoid it for a single
provider with a few tools (use the provider SDK + Pydantic). In all cases keep domain logic (risk, consensus, costs) in
our own modules.

## References
LangChain v1 release notes and migration guide (`doc-langchain-v1`), PyPI `langchain` 1.6.0 (`lib-langchain`), LangGraph (`lib-langgraph`).

## Related
[LangGraph](langgraph.md) · [Framework selection](framework-selection.md) · [Provider abstraction](../llms/provider-abstraction-routing-reliability.md) · [Retrieval](../rag/retrieval-hybrid-reranking-query.md)

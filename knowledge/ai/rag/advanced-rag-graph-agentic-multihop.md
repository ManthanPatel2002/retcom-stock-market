---
id: ai.rag.advanced-rag-graph-agentic-multihop
title: Advanced RAG — Multi-hop Retrieval, Graph RAG, Agentic RAG, Self-RAG and Corrective RAG
domain: ai-engineering
subdomain: rag
topics: [multi-hop-retrieval, graph-rag, knowledge-graph, agentic-rag, self-rag, corrective-rag, query-decomposition, iterative-retrieval]
markets: [IN, global]
asset_classes: [multi]
tech_stack: [langgraph, anthropic, postgresql]
doc_type: concept
sources: [arxiv-2404.16130, arxiv-2310.11511, arxiv-2401.15884, arxiv-2210.03629, blog-anthropic-effective-agents]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-06-12
version: 1.0.0
license: internal
reliability: medium
status: draft
agents: [coding-agents, financial-advisor]
related: [retrieval-hybrid-reranking-query.md, rag-architecture.md, ../agentic-ai/agent-fundamentals.md, ../frameworks/langgraph.md, ../nlp/information-extraction-ner-events.md]
tags: [multihop, decomposition, knowledge-graph, entity-graph, community-summaries, agentic-retrieval, retrieval-grader, crag, self-reflection]
---

# Advanced RAG: Multi-hop, Graph RAG, Agentic RAG

## Summary
Single-shot retrieval fails on questions that need several facts combined ("How would an RBI rate hike affect a
leveraged NBFC's NIM, and which of my watchlist stocks are exposed?"). **Multi-hop** retrieval decomposes the question
and retrieves step by step. **Graph RAG** (`arxiv-2404.16130`, preprint) builds an entity/relationship graph and
community summaries for global questions. **Agentic RAG** lets an agent decide when and what to retrieve, check
results, and retry (Self-RAG `arxiv-2310.11511`, Corrective RAG `arxiv-2401.15884` — the latter a preprint). These add
latency, cost and failure modes; use them only when evaluation shows simple hybrid RAG fails on the needed question
types **[Strategy]**.

## Techniques
| Technique | How it works | Good for | Cost/risk |
|---|---|---|---|
| **Query decomposition** | LLM splits the question into sub-questions; retrieve per sub-question; combine | Comparative and causal-chain questions | Sub-questions can drift |
| **Iterative / multi-hop** | Retrieve → read → generate the next query from what was found (ReAct-style, `arxiv-2210.03629`) | Following references (circular → amendment) | Loops; need a step budget |
| **Graph RAG** | Extract entities and relations into a graph; cluster into communities; summarise; retrieve over graph + text | "What themes run across all results this season?"; group-company relationships | Expensive indexing; extraction errors propagate; preprint evidence |
| **Knowledge graph lookup** (structured) | Typed graph of companies, promoters, subsidiaries, sectors, index membership; queried by code | Exposure questions ("all Adani-group stocks in my portfolio") | Maintenance; data licences |
| **Self-RAG** | Model decides to retrieve and critiques its own output with reflection tokens (trained model) | Research setting | Needs specially trained model |
| **Corrective RAG (CRAG)** | A retrieval evaluator grades retrieved docs; low quality → rewrite query / alternative source | Robustness to bad retrieval | Extra grader calls |
| **Agentic RAG** | An agent with `search_knowledge`, `get_*` data tools and a budget plans its own retrieval | Open-ended research by trader agents | Non-deterministic; must log and bound |

## Recommended pattern for Retcom **[Strategy]**
1. Start with hybrid retrieval + reranking (single shot). Measure failures by question type.
2. Add a **retrieval grader** step (CRAG-style): if top passages do not answer, rewrite once and retry, then answer
   "not in knowledge base".
3. For multi-part questions, **decompose in code-defined steps** (a workflow, not a free agent): e.g.
   (a) retrieve the concept (rate hike → NIM), (b) call data tools for the user's holdings and sector tags,
   (c) combine with citations.
4. A **structured company graph** (promoter group, subsidiaries, sector, index membership, F&O eligibility) built from
   exchange master data is more valuable than LLM-extracted Graph RAG for our use case; LLM-extracted relations
   (supplier/customer) are secondary and must carry evidence.
5. Agentic retrieval by trader agents already happens via `Read/Grep` on the knowledge files — keep it bounded by the
   existing "read only the sections you need" rule and `knowledge_used` citations.

## Python: bounded corrective retrieval loop (sketch)
```python
from collections.abc import Callable


def corrective_retrieve(
    question: str,
    search: Callable[[str], list[str]],
    grade: Callable[[str, list[str]], bool],
    rewrite: Callable[[str], str],
    max_rounds: int = 2,
) -> list[str] | None:
    """search → grade → (rewrite → search) at most max_rounds; None means 'not in knowledge base'."""
    query = question
    for _ in range(max_rounds):
        passages = search(query)
        if passages and grade(question, passages):
            return passages
        query = rewrite(query)
    return None
```
`grade` can be a small/cheap model call with a yes/no structured output, validated against human labels on the golden set.

## Evaluation
Add multi-hop questions to the golden set with expected supporting chunks per hop; measure hop-level recall, final
answer faithfulness, number of retrieval calls, latency and cost per answer; compare against single-shot baselines.

## Failure modes
Unbounded loops; compounding extraction errors in graphs; graph built with relations from the future (backtests);
agents retrieving irrelevant but plausible passages and over-trusting them; cost explosions on simple questions (route
simple questions to single-shot).

## References
`arxiv-2404.16130` (Graph RAG, preprint), `arxiv-2310.11511` (Self-RAG, ICLR 2024), `arxiv-2401.15884` (CRAG, preprint),
`arxiv-2210.03629` (ReAct), Anthropic "Building effective agents" (`blog-anthropic-effective-agents`).

## Related
[Retrieval](retrieval-hybrid-reranking-query.md) · [RAG architecture](rag-architecture.md) · [Agent fundamentals](../agentic-ai/agent-fundamentals.md) ·
[LangGraph](../frameworks/langgraph.md) · [Entity extraction](../nlp/information-extraction-ner-events.md)

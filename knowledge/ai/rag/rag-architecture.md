---
id: ai.rag.rag-architecture
title: RAG Architecture for a Financial Advisor — Components, Data Types and How Each Is Handled
domain: ai-engineering
subdomain: rag
topics: [retrieval-augmented-generation, rag-architecture, knowledge-types, structured-data-tools, document-rag, research-papers, historical-market-data, company-documents]
markets: [IN, US, global]
asset_classes: [multi]
tech_stack: [postgresql, pgvector, anthropic, pydantic]
doc_type: architecture
sources: [arxiv-2005.11401, arxiv-2307.03172, doc-pgvector, doc-claude-citations, std-owasp-llm-top10]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-06-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [all]
related: [ingestion-parsing-chunking.md, embeddings-and-vector-databases.md, retrieval-hybrid-reranking-query.md, advanced-rag-graph-agentic-multihop.md, rag-evaluation-grounding-observability.md, ../architecture/rag-integration-plan.md, ../../25-ai-ml/rag-for-financial-knowledge.md]
tags: [rag, retrieval, generation, grounding, tools-vs-retrieval, numbers-from-tools, knowledge-store, freshness]
---

# RAG Architecture for a Financial Advisor

## Summary
**Retrieval-augmented generation (RAG)** (`arxiv-2005.11401`) answers with passages retrieved from our own sources
instead of model memory. The policy for Retcom is already set in `../../25-ai-ml/rag-for-financial-knowledge.md`:
**methods and rules come from the knowledge base; numbers come from tools/SQL; every fact is cited**. This doc gives
the full component architecture and — most importantly — how **different kinds of content must be handled
differently**. The single biggest RAG mistake in finance is to embed numeric market data as text and "retrieve" prices.

## Components
```
            ┌──────────── offline / scheduled ────────────┐
 sources →  │ fetch → parse/OCR → clean → chunk → enrich  │ → stores
            │        (metadata, hashes, markers)           │    ├─ document store (chunks + metadata) — Postgres
            └──────────────────────────────────────────────┘    ├─ lexical index (tsvector/BM25)
                                                                ├─ vector index (pgvector HNSW)
                                                                └─ structured stores (hist prices, fundamentals, events)
 query → understand (classify, rewrite, filters) → retrieve (hybrid) → fuse (RRF) → rerank → compress
       → assemble context (+ tool results with snapshot_id/as_of) → generate (structured, cited)
       → validate (schema, citations, numbers vs tools) → answer / refuse → log trace + feedback
```

## Content types and how to handle each
| Content | Examples | Store | Retrieval | Update cadence | Special rules |
|---|---|---|---|---|---|
| **Financial knowledge** (concepts, rules, playbooks) | This knowledge base | Chunks + metadata (catalog.json), hybrid index | Hybrid + reranker; filter by domain/market/asset class | On every commit (hash-based incremental) | Keep markers ([Fact], [Changes often]); prefer `02-official-sources` for rules; respect `review_by`. |
| **Historical market data** (prices, volumes, indicators, OI) | `hist` store, md-bulk Parquet | Relational/columnar tables — **not embedded** | **Tools/SQL** with typed parameters (`get_ohlcv`, `compute_indicator`) | Daily/intraday | Numbers only from tools with `snapshot_id`/`as_of`; never from text chunks. |
| **Fundamentals** (statements, ratios) | Results filings, shareholding | Tables with `filed_on`, `period_end`, `consolidated` flag | Tools (`get_fundamentals(isin, as_of)`) | Per filing | Point-in-time queries; restatements versioned. |
| **Company documents** (announcements, annual reports, transcripts, presentations) | NSE/BSE filings, call transcripts | Chunks with `symbol`, `doc_type`, `filed_on`, page numbers | Hybrid with **mandatory symbol + date filters**; parent-document retrieval | Per filing (event-driven) | Cite page; never mix companies; licence of third-party transcripts. |
| **News** | Pipeline items | News DB (headline, URL, first_seen, entities, scores) | Structured queries by symbol/time; semantic search for clustering only | Streaming | Time-bounded; label old news with date; dedup. |
| **Research papers / technical docs** | arXiv, library docs | Summaries we write (this KB) + registry links | Via the KB | On review | Store our summaries, not full copyrighted text; record peer-review status. |
| **Regulations / circulars** | SEBI, NSE, RBI | Dated rule records (`02-official-sources/rules-data-spec.md`) + chunks | Filter by effective date | When circulars change | **[Changes often]** values must come from the rules table with effective dates. |
| **User data** (portfolio, preferences) | Backend DB | Per-user tables | Server-side tools with authz | Live | Never in a shared vector index; never in prompts of other users (DPDP, CLAUDE.md). |

## Design decisions (recommended for Retcom) **[Strategy]**
1. **Store:** PostgreSQL (already the system database) with **pgvector** + built-in full-text search — one system to
   operate, transactional updates, SQL filters on metadata. Re-evaluate a dedicated vector DB (Qdrant) only if
   corpus size or latency needs grow (see `embeddings-and-vector-databases.md`). Verify the deployed Postgres has the
   pgvector extension available before building.
2. **Corpus is small** (≈ 270 Markdown files today ≈ a few thousand chunks): hybrid retrieval + reranking is cheap;
   the hard problems are **metadata filters, freshness and grounding**, not scale.
3. **Agents today use grep + file reads** (Claude Code agents with `Read/Grep`). RAG should be offered as an
   additional tool (`search_knowledge(query, filters)`), not a replacement, until retrieval evaluation shows it is
   better (`../architecture/rag-integration-plan.md`).
4. **Long-context alternative:** frontier models accept very long contexts, but relevance still matters (models use
   middle-of-context information less reliably, `arxiv-2307.03172`) and cost scales with tokens — retrieve, then
   provide focused context.

## Generation contract
- System prompt: answer only from provided context and tool results; say "not in knowledge base / data" otherwise.
- Output: structured (Pydantic schema) with `claims[] {text, citations[], kind: fact|strategy|opinion|forecast}`.
- Citations: knowledge chunks by `chunk_id` (`file#heading`); data by `snapshot_id` + `as_of`; documents by
  URL + page. Claude's citations feature returns exact spans for supplied documents (`doc-claude-citations`).
- Post-validation: every number in the answer must match a tool result or a cited chunk (string/number match);
  otherwise flag or drop.

## Failure modes
Retrieving the wrong company's filing (no symbol filter); stale rule values; numeric hallucination from text chunks;
mixing forecasts with facts; prompt injection from retrieved news/filings (treat as data, OWASP LLM01 —
`std-owasp-llm-top10`); copyrighted full texts in the index; user data leaking across users.

## References
`arxiv-2005.11401`, `arxiv-2307.03172`, pgvector (`doc-pgvector`), Claude citations (`doc-claude-citations`), `std-owasp-llm-top10`.

## Related
[Ingestion](ingestion-parsing-chunking.md) · [Embeddings & vector DBs](embeddings-and-vector-databases.md) · [Retrieval](retrieval-hybrid-reranking-query.md) ·
[Advanced RAG](advanced-rag-graph-agentic-multihop.md) · [Evaluation](rag-evaluation-grounding-observability.md) · [Integration plan](../architecture/rag-integration-plan.md) · [RAG policy](../../25-ai-ml/rag-for-financial-knowledge.md)

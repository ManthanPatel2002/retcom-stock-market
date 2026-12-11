---
id: ai.rag.retrieval-hybrid-reranking-query
title: Retrieval — BM25/Sparse, Dense, Hybrid Fusion (RRF), Reranking, Query Rewriting, Multi-query and Context Compression
domain: ai-engineering
subdomain: rag
topics: [bm25, sparse-retrieval, dense-retrieval, hybrid-retrieval, reciprocal-rank-fusion, reranking, cross-encoder, late-interaction, query-rewriting, multi-query, hyde, context-compression, metadata-filtering]
markets: [global, IN]
asset_classes: [multi]
tech_stack: [postgresql, pgvector, sentence-transformers, rank-bm25, anthropic]
doc_type: how-to
sources: [paper-bm25-2009, paper-rrf-2009, arxiv-1901.04085, arxiv-2004.12832, arxiv-2212.10496, arxiv-2307.03172, doc-qdrant-hybrid, book-ir-manning, lib-rank-bm25]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-06-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents]
related: [embeddings-and-vector-databases.md, rag-architecture.md, advanced-rag-graph-agentic-multihop.md, rag-evaluation-grounding-observability.md, ../../25-ai-ml/rag-for-financial-knowledge.md]
tags: [bm25, tf-idf, tsvector, ts_rank, rrf-k-60, cross-encoder, colbert, hyde, query-expansion, hinglish, mmr, compression]
---

# Retrieval: Sparse, Dense, Hybrid, Reranking, Query Transformation

## Summary
Finance questions mix **exact terms** ("STT on options exercise", "Rule 112A", "SPAN margin", "ASM stage 2") and
**concepts** ("how to size a trade in a volatile market"). **Sparse/lexical** retrieval (BM25) catches exact terms;
**dense** retrieval catches meaning. **Hybrid** retrieval runs both and fuses ranks with **reciprocal rank fusion
(RRF)** (`paper-rrf-2009`), then a **reranker** orders the top candidates precisely. This is the pipeline already
chosen in `../../25-ai-ml/rag-for-financial-knowledge.md` §2.

## Components
| Stage | Method | Notes |
|---|---|---|
| Metadata pre-filter | SQL WHERE on domain, markets, asset_classes, symbol, date, `review_by` | Apply **before** ranking. |
| Sparse | **BM25** (`paper-bm25-2009`): `Σ IDF(q)·tf·(k1+1)/(tf + k1(1−b+b·len/avglen))`, k1≈1.2, b≈0.75 | Postgres `ts_rank_cd` is a usable lexical ranker (not exactly BM25); `rank_bm25` library for in-memory BM25 on small corpora (last release 2022). |
| Dense | Cosine similarity on embeddings | `embeddings-and-vector-databases.md` |
| Fusion | **RRF**: `score(d) = Σ_r 1/(k + rank_r(d))`, k = 60 | Rank-based → no score normalisation needed; Qdrant has it built in (weighted RRF since v1.17 per docs). |
| Rerank | **Cross-encoder** scores (query, passage) jointly (`arxiv-1901.04085`); or LLM-as-reranker | Rerank top 20–50 → keep 5–10. Late-interaction (ColBERT, `arxiv-2004.12832`) is a middle ground. |
| Diversity | MMR (max marginal relevance) | Avoid five near-identical chunks. |
| Compression | Keep only relevant sentences/sections; parent-document expansion when needed | Fewer tokens, less distraction (`arxiv-2307.03172`). |

## Query transformation
- **Classification/routing:** is this a rules question (→ `02-official-sources` + rules table), a data question
  (→ tools, not RAG), a strategy question, or out of scope?
- **Rewriting:** normalise Hinglish/Gujarati-English and typos ("stt kitna lagta hai option pe" → "STT rate on options");
  keep the original query too.
- **Expansion:** add abbreviations/synonyms from a glossary (the KB `GLOSSARY.md` and front-matter `tags`).
- **Multi-query:** generate 3–5 paraphrases, retrieve for each, fuse with RRF — improves recall for vague questions.
- **HyDE** (`arxiv-2212.10496`): embed a hypothetical answer instead of the question — helps dense retrieval for
  short queries; never show the hypothetical answer to users.
- **Decomposition:** split multi-part questions (→ `advanced-rag-graph-agentic-multihop.md`).

## Python: hybrid retrieval in Postgres + RRF (SQLAlchemy, parameterised)
```python
from collections import defaultdict
from sqlalchemy import text
from sqlalchemy.engine import Connection

LEXICAL = text("""
  SELECT chunk_id FROM kb_chunk
  WHERE body_tsv @@ websearch_to_tsquery('english', :q) AND :asset = ANY(asset_classes)
  ORDER BY ts_rank_cd(body_tsv, websearch_to_tsquery('english', :q)) DESC LIMIT :k""")
DENSE = text("""
  SELECT chunk_id FROM kb_chunk WHERE :asset = ANY(asset_classes)
  ORDER BY embedding <=> CAST(:qvec AS vector) LIMIT :k""")


def hybrid_search(
    conn: Connection, q: str, qvec: list[float], asset: str, k: int = 50, rrf_k: int = 60
) -> list[str]:
    ranked: dict[str, float] = defaultdict(float)
    for stmt, params in ((LEXICAL, {"q": q}), (DENSE, {"qvec": str(qvec)})):
        rows = conn.execute(stmt, {**params, "asset": asset, "k": k}).scalars().all()
        for rank, cid in enumerate(rows, start=1):
            ranked[cid] += 1.0 / (rrf_k + rank)
    return [cid for cid, _ in sorted(ranked.items(), key=lambda x: x[1], reverse=True)]
```
Then rerank the top 30 with a cross-encoder or a small LLM call and keep the best 5–10. Input `q` comes from users →
length-limit it and validate; `websearch_to_tsquery` safely parses free text (no SQL injection because it is a bound
parameter).

## Tuning and evaluation
On the golden set: recall@k for sparse, dense, hybrid; nDCG@10 after reranking; latency per stage. Tune k (candidate
depth), RRF k, reranker cut-off, and filters. Keep a per-query-type breakdown (rules / concepts / strategy / US).

## Failure modes
Filtering after ANN (empty results); English stemming breaking tickers (index symbols as exact tokens in a separate
column); reranker trained on web data misjudging finance; multi-query drift (paraphrases change meaning); compression
dropping the marker line ([Changes often]) that the answer must show.

## References
`paper-bm25-2009`, `paper-rrf-2009`, `arxiv-1901.04085`, `arxiv-2004.12832`, `arxiv-2212.10496`, `arxiv-2307.03172`,
Qdrant hybrid queries, `book-ir-manning`.

## Related
[Embeddings & vector DBs](embeddings-and-vector-databases.md) · [RAG architecture](rag-architecture.md) · [Advanced RAG](advanced-rag-graph-agentic-multihop.md) ·
[Evaluation](rag-evaluation-grounding-observability.md) · [RAG policy](../../25-ai-ml/rag-for-financial-knowledge.md)

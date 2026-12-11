---
id: ai.rag.embeddings-and-vector-databases
title: Embedding Models and Vector Databases — pgvector, Qdrant, Chroma, FAISS (selection and operation)
domain: ai-engineering
subdomain: rag
topics: [embedding-models, dense-vectors, sparse-vectors, vector-databases, ann-search, hnsw, ivf, quantization, pgvector, qdrant, chroma, faiss]
markets: [global]
asset_classes: [multi]
tech_stack: [pgvector, postgresql, qdrant, chromadb, faiss, sentence-transformers]
doc_type: comparison
sources: [arxiv-1908.10084, arxiv-2210.07316, arxiv-1603.09320, arxiv-2401.08281, doc-pgvector, doc-qdrant-hybrid, lib-qdrant-client, lib-chromadb, lib-faiss-cpu, lib-pgvector, lib-sentence-transformers]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-06-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents]
related: [rag-architecture.md, retrieval-hybrid-reranking-query.md, ingestion-parsing-chunking.md, ../architecture/rag-integration-plan.md, ../libraries/python-library-guide.md]
tags: [embeddings, cosine, hnsw, ef_search, halfvec, sparsevec, iterative-scan, mteb, multilingual, hinglish]
---

# Embedding Models and Vector Databases

## Summary
**Embeddings** map text to vectors so that similar meanings are close (cosine similarity). A **vector database**
stores them with an **approximate nearest neighbour (ANN)** index, usually **HNSW** (`arxiv-1603.09320`), plus metadata
filters. For Retcom's small corpus (thousands of chunks) the recommended store is **PostgreSQL + pgvector**, already
named in the existing RAG policy; Qdrant is the upgrade path if hybrid search inside one engine, scale or filtering
performance becomes the bottleneck **[Strategy]**.

## Embedding models
- **Bi-encoders** (sentence-embedding models, `arxiv-1908.10084`) embed query and document separately → fast
  retrieval. Quality varies by domain and language; the **MTEB** benchmark (`arxiv-2210.07316`) ranks general models
  but finance-specific and Indian-English/Hinglish performance must be tested on our own golden set.
- Options: hosted embedding APIs (OpenAI, Google, Voyage-class providers — check each provider's current model list
  and data-use terms), or local open models via `sentence-transformers` (6.3.0 checked 2026-12-12) on CPU. Anthropic
  does not offer its own embedding model **[Uncertain — verify current docs]**.
- Choose by: retrieval recall on our golden set, dimension (storage: 1,024-d float32 ≈ 4 KB/chunk), max input length,
  multilingual support (Hindi/Gujarati-English queries), licence, cost, latency, and whether data leaves our servers.
- **Pin the model + version** in chunk metadata; changing it requires re-embedding everything (new index version).
- Normalise vectors to unit length → cosine = dot product.
- **Sparse/lexical vectors** (BM25 or learned sparse like SPLADE) complement dense vectors for exact terms
  (STT, 112A, SPAN, ticker symbols).

## Vector store comparison (versions checked 2026-12-12)
| Store | Type | Strengths | Weaknesses | Fit for Retcom |
|---|---|---|---|---|
| **pgvector** (extension; python client 0.5.1) | Postgres extension: `vector`, `halfvec` (≤ 4,000-d indexed), `sparsevec` (since 0.7.0); HNSW & IVFFlat; **iterative index scans** for filtered queries (since 0.8.0) | Same DB as app data; SQL joins and filters; transactions; backups already exist; full-text search (`tsvector`) next to vectors | Hybrid fusion written in SQL by us; tuning HNSW memory on small VMs | **Recommended default** |
| **Qdrant** (client 1.20.1) | Dedicated vector DB (Rust) | Payload filtering, named dense + sparse vectors, built-in hybrid via Query API prefetch + RRF/DBSF fusion (`doc-qdrant-hybrid`), quantisation | Another service to run, secure and back up | Upgrade path |
| **Chroma** (1.5.9) | Embedded/server vector DB | Very easy local prototyping | Fewer production controls; last release 2026-05 — check activity | Prototypes, notebooks |
| **FAISS** (faiss-cpu 1.16.1, `arxiv-2401.08281`) | Library (in-process indexes) | Fastest raw ANN, many index types (IVF, PQ, HNSW) | No persistence/metadata/filters by itself; you build the service | Research / offline batch similarity |

## pgvector essentials
```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE kb_chunk (
  chunk_id      text PRIMARY KEY,
  doc_id        text NOT NULL,
  domain        text NOT NULL,
  markets       text[] NOT NULL,
  asset_classes text[] NOT NULL,
  review_by     date,
  body          text NOT NULL,
  body_tsv      tsvector GENERATED ALWAYS AS (to_tsvector('english', body)) STORED,
  embedding     vector(1024) NOT NULL,          -- dimension of the pinned model
  embed_model   text NOT NULL,
  chunk_sha256  text NOT NULL
);
CREATE INDEX ON kb_chunk USING hnsw (embedding vector_cosine_ops);
CREATE INDEX ON kb_chunk USING gin (body_tsv);
CREATE INDEX ON kb_chunk USING gin (asset_classes);
```
Query (parameterised from Python via SQLAlchemy — never string-formatted SQL, repo rule):
`SELECT chunk_id, 1 - (embedding <=> :q) AS score FROM kb_chunk WHERE :asset = ANY(asset_classes) ORDER BY embedding <=> :q LIMIT 50;`
For selective filters enable iterative scans (`SET hnsw.iterative_scan = relaxed_order;`, pgvector ≥ 0.8) so the
filter does not empty the result. Tune `hnsw.ef_search` (recall vs latency). Schema changes go through Alembic
migrations (`stock-market/migrations`).

## Python: embedding with sentence-transformers (local, optional dependency)
```python
from sentence_transformers import SentenceTransformer
import numpy as np


def embed(texts: list[str], model_name: str) -> np.ndarray:
    """model_name from config (pinned name + revision). Returns L2-normalised float32 vectors."""
    model = SentenceTransformer(model_name)
    return model.encode(
        texts, normalize_embeddings=True, batch_size=32, convert_to_numpy=True
    ).astype(np.float32)
```

## Evaluation
Recall@k and MRR on the golden question set per embedding model; ANN recall vs exact search (sample queries, compare
top-k with brute force); latency p50/p95; index size and RAM on the deployment VM.

## Failure modes
Mixed embedding models in one index; un-normalised vectors with cosine assumptions; filters applied after ANN
(empty results); dimension mismatch after a model change; sending private user data to a hosted embedding API without
a data-processing review; choosing a model by public leaderboard only.

## References
`arxiv-1908.10084`, `arxiv-2210.07316`, `arxiv-1603.09320`, `arxiv-2401.08281`, pgvector README/changelog
(`doc-pgvector`), Qdrant hybrid queries (`doc-qdrant-hybrid`), library docs.

## Related
[RAG architecture](rag-architecture.md) · [Retrieval](retrieval-hybrid-reranking-query.md) · [Ingestion](ingestion-parsing-chunking.md) ·
[Integration plan](../architecture/rag-integration-plan.md) · [Library guide](../libraries/python-library-guide.md)

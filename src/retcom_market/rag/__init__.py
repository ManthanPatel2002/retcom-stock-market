"""Knowledge search (RAG) for the advisor chat.

Ingestion, chunking, embeddings, Qdrant hybrid search, citations, freshness and evaluation.
Unstructured text only: prices, bars, fundamentals and backtests stay in SQL and are served by
deterministic tools. See docs/advisor-chat/ARCHITECTURE.md."""

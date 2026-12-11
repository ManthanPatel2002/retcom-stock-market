---
id: ai.rag.ingestion-parsing-chunking
title: Document Ingestion — Parsing, OCR, Chunking Strategies, Metadata Extraction and Incremental Ingestion
domain: ai-engineering
subdomain: rag
topics: [document-ingestion, parsing, ocr, chunking, semantic-chunking, parent-child-chunks, metadata-extraction, incremental-ingestion, content-hashing, deduplication]
markets: [IN, US, global]
asset_classes: [multi]
tech_stack: [python, pypdf, postgresql, pgvector]
doc_type: how-to
sources: [arxiv-2307.03172, doc-claude-citations, doc-pgvector, book-ir-manning]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-06-12
version: 1.0.1
license: internal
reliability: medium
status: draft
agents: [coding-agents]
related: [rag-architecture.md, embeddings-and-vector-databases.md, rag-evaluation-grounding-observability.md, ../METADATA-SCHEMA.md, ../nlp/filings-earnings-calls-and-summarization.md, ../../25-ai-ml/rag-for-financial-knowledge.md]
tags: [markdown-splitter, heading-chunks, tables, pdf, ocr, scanned, sha256, upsert, tombstone, chunk-id]
---

# Document Ingestion, Parsing, OCR, Chunking, Metadata

## Summary
Retrieval quality is decided at ingestion. For this knowledge base the rules are simple because the Markdown is
well structured: **split by headings, keep tables and code blocks whole, attach rich metadata, and re-ingest
incrementally by content hash** (policy in `../../25-ai-ml/rag-for-financial-knowledge.md` §1). Company PDFs are
harder: layout, tables and scans need parsing/OCR with page provenance.

## Parsing by format
| Format | Tooling options | Notes |
|---|---|---|
| Markdown (this KB) | Own parser: front matter + heading tree | Deterministic; no external dependency needed. |
| HTML (exchange pages, docs) | `defusedxml`/HTML parser; readability extraction | Strip navigation; keep tables. Respect robots/terms. |
| Text PDFs (results, annual reports) | `pypdf` (text), table extractors (camelot/pdfplumber-class tools — optional), or the LLM's native PDF input | Keep page numbers; detect columns; tables → CSV/Markdown. |
| Scanned PDFs | OCR (Tesseract via pytesseract, or cloud OCR) | Check OCR confidence; digits are error-prone (validate with accounting identities). |
| XBRL / structured filings | XML parsing with `defusedxml` (never plain `xml` on untrusted input) | Preferred source for numbers. |
| Spreadsheets | `openpyxl` (already a dependency) | Units and sheet names as metadata. |

**Security:** parse untrusted files in a sandboxed worker with size/page limits and timeouts; never `eval` content;
XML via `defusedxml` (repo already does this).

## Chunking strategies
| Strategy | How | Best for |
|---|---|---|
| **Structure-aware (heading) chunking** | One chunk per `##`/`###` section; split long sections on paragraph boundaries | This KB, docs — **default** |
| Fixed-size with overlap | N tokens, 10–15% overlap | Unstructured text, transcripts |
| Semantic chunking | Split where embedding similarity between sentences drops | Long narrative documents (annual reports) |
| **Parent–child (small-to-big)** | Embed small child chunks; return the parent section to the LLM | Filings: precise match, enough context |
| Table-aware | Each table as its own chunk with its caption + column headers repeated | Financial statements |
| Contextual headers | Prepend `title > heading path` (and a 1-line doc summary) to each chunk before embedding | Improves retrieval of short sections |

Targets: 300–800 tokens per chunk (existing policy); never split a table, formula block or code block; keep the
marker lines with their paragraph.

## Chunk metadata (inherits document metadata — `../METADATA-SCHEMA.md`)
`chunk_id = <doc_id>#<heading-slug>#<n>`, `heading_path`, `markers` (fact/strategy/opinion/uncertain/changes_often),
`has_table`, `has_code`, `has_formula`, `symbols` (for company docs), `doc_date`/`filed_on`, `page_from/page_to`,
`doc_sha256`, `chunk_sha256`, `ingest_version`, `embedding_model` + version.

## Incremental ingestion (hash-based)
1. Build the catalog (`bin/kb catalog`) → per file `sha256`.
2. Compare with the stored hashes: new → insert; changed → re-chunk, upsert changed chunks by `chunk_sha256`,
   delete chunks that no longer exist (tombstone); unchanged → skip.
3. Changing the embedding model → full re-embed into a **new index version**, switch atomically after evaluation.
4. Log every ingestion run (files added/changed/removed, chunk counts, errors).

## Python: heading-aware Markdown chunker (no dependencies)
```python
import hashlib
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    heading_path: tuple[str, ...]
    text: str
    sha256: str


_FENCE = re.compile(r"^`{3}")  # three backticks (written so this block renders)
_HEADING = re.compile(r"^(#{1,3})\s+(.*)$")


def chunk_markdown(doc_id: str, body: str, max_chars: int = 3000) -> list[Chunk]:
    """Split on #, ##, ### headings (not inside code fences); split long sections on blank lines."""
    chunks: list[Chunk] = []
    path: list[str] = []
    buf: list[str] = []
    in_code = False

    def flush() -> None:
        text = "\n".join(buf).strip()
        if not text:
            return
        parts, cur = [], ""
        for para in text.split("\n\n"):  # tables/code have no blank lines inside → stay whole
            if cur and len(cur) + len(para) > max_chars:
                parts.append(cur)
                cur = para
            else:
                cur = f"{cur}\n\n{para}" if cur else para
        parts.append(cur)
        slug = re.sub(r"[^a-z0-9]+", "-", (path[-1] if path else "intro").lower()).strip("-")
        for i, p in enumerate(parts):
            chunks.append(
                Chunk(
                    f"{doc_id}#{slug}#{i}", tuple(path), p, hashlib.sha256(p.encode()).hexdigest()
                )
            )

    for line in body.splitlines():
        if _FENCE.match(line):
            in_code = not in_code
        m = None if in_code else _HEADING.match(line)
        if m:
            flush()
            buf = []
            level = len(m.group(1))
            path = path[: level - 1] + [m.group(2).strip()]
        buf.append(line)
    flush()
    return chunks
```

## Evaluation
Chunk statistics (size distribution, % of tables split = must be 0), retrieval recall@k on the golden set before and
after a chunking change, ingestion idempotency test (running twice changes nothing), deletion test (removed section
disappears from the index).

## Failure modes
Splitting tables/formulas; losing heading context; duplicate chunks from copied sections; stale chunks after file
deletion; OCR errors in numbers; mixing embedding model versions in one index; ingesting copyrighted documents.

## References
Existing policy (`../../25-ai-ml/rag-for-financial-knowledge.md`), `arxiv-2307.03172`, Claude PDF/citations docs, pgvector, `book-ir-manning`.

## Related
[RAG architecture](rag-architecture.md) · [Embeddings & vector DBs](embeddings-and-vector-databases.md) · [Evaluation](rag-evaluation-grounding-observability.md) ·
[Metadata schema](../METADATA-SCHEMA.md) · [Filings](../nlp/filings-earnings-calls-and-summarization.md)

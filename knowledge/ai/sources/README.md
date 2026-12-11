---
id: ai.meta.sources-readme
title: Source Registry — How Sources Are Added, Verified and Licensed
domain: meta
subdomain: sources
topics: [source-registry, provenance, verification, licensing, citation-policy]
markets: [n/a]
asset_classes: [n/a]
tech_stack: [json]
doc_type: instructions
sources: []
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-06-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents]
related: [../METADATA-SCHEMA.md, ../README.md, ../governance/regulation-licensing-and-authorization.md]
tags: [registry, sources, arxiv, pypi, official-docs, licence, copyright, verification-status, no-fabrication]
---

# Source Registry

## Summary
`source-registry.json` holds one record per source cited by `knowledge/ai/` docs (188 records on 2026-12-12). Docs cite
**ids** in their front matter (`sources: [...]`) and in the text (`` `arxiv-1706.03762` ``); the registry holds URL,
type, publisher, date, version, licence, reliability, and — most importantly — an **honest verification status**.
`bin/kb check` fails if a doc cites an id that is not in the registry.

## Id conventions
| Prefix | Type | Example |
|---|---|---|
| `arxiv-<id>` | arXiv paper (peer-review status in `publisher`/`peer_review`) | `arxiv-2005.11401` |
| `paper-<author>-<year>` | Journal/conference paper without arXiv id | `paper-engle-1982` |
| `book-<short>` | Book | `book-afml` |
| `lib-<pypi-name>` | Python package (version from PyPI on the retrieval date) | `lib-polars` |
| `doc-<topic>` | Official documentation page | `doc-langgraph-interrupts` |
| `blog-<org>-<topic>` | Vendor engineering blog | `blog-anthropic-effective-agents` |
| `reg-<regulator>-<topic>` | Regulator document | `reg-sebi-ai-consultation-2025` |
| `ex-<exchange>-<topic>` | Exchange/data-vendor policy | `ex-nse-data-policy` |
| `std-<body>-<topic>` / `law-<country>-<act>` | Standards / laws | `std-nist-ai-rmf`, `law-india-dpdp-2023` |

## Verification status values (be honest)
- `arxiv-api-checked` — id, title, first author and date confirmed via the arXiv API.
- `pypi-json-checked` — version/licence/release date read from PyPI JSON.
- `web-fetched` — the page was fetched and the cited facts were read on it.
- `web-search-checked` — existence/status confirmed by search results; full text **not** read.
- `citation-not-rechecked` — well-known reference cited from knowledge; confirm before quoting specifics.
Never upgrade a status without doing the check. If a fact could not be verified, the doc marks it **[Uncertain]**.

## Adding a source
1. Prefer official/primary sources: official docs, regulator/exchange documents, peer-reviewed papers, maintained
   library docs. Vendor blogs only for their own products.
2. Add the record (all fields; `retrieved` = today; licence if known, else `"unknown"`).
3. Cite the id in the doc's front matter and text; run `bin/kb check`.
4. Never invent URLs, versions, authors or DOIs. If unsure, leave the field empty and say so in `verification`.

## Licensing and copyright rules
- Store **metadata and our own summaries**, not copies of copyrighted papers, books, news articles or paid reports.
- Market data and broker data follow their licence terms (`../governance/regulation-licensing-and-authorization.md`);
  do not ingest data whose licence forbids our use.
- Respect robots.txt, API terms and rate limits when fetching; declare a generic User-Agent where required (no
  personal details).
- Open-weight models and datasets: record the licence from the model/dataset card before use.

## Known limits (2026-12-12)
- Several regulator entries are `web-search-checked` only (SEBI Reg. 16C text, NSE circular 85/2026, SEBI AI cyber
  advisory) — read in full before relying on details.
- Books and classic papers are mostly `citation-not-rechecked`.
- Library versions go stale quickly; re-check PyPI before adding a dependency.

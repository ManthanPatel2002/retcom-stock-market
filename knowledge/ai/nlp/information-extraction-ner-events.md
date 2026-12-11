---
id: ai.nlp.information-extraction-ner-events
title: Information Extraction — Named Entity Recognition, Entity Resolution and Event Extraction for Market News and Filings
domain: artificial-intelligence
subdomain: nlp
topics: [named-entity-recognition, entity-resolution, entity-linking, event-extraction, relation-extraction, symbol-mapping, isin, fuzzy-matching]
markets: [IN, US]
asset_classes: [equity, multi]
tech_stack: [rapidfuzz, pydantic, anthropic, polars]
doc_type: how-to
sources: [arxiv-1810.04805, doc-claude-structured, lib-transformers, book-ir-manning]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-06-12
version: 1.0.0
license: internal
reliability: medium
status: draft
agents: [news-trader, fundamental-trader, money-flows, coding-agents]
related: [financial-sentiment-and-finbert.md, filings-earnings-calls-and-summarization.md, news-relevance-credibility-and-event-signals.md, ../rag/advanced-rag-graph-agentic-multihop.md, ../../news/primary-sources.md]
tags: [ner, entity-linking, isin, nse-symbol, bse-scrip-code, alias-table, event-schema, slot-filling, dedup]
---

# Information Extraction: NER, Entity Resolution, Event Extraction

## Summary
Before any news or filing can affect a recommendation, the system must answer: **which company is this about**
(entity recognition + resolution to an NSE symbol / ISIN), **what happened** (event type and its fields: amount, date,
counterparty), and **when did we first know** (timestamp). Errors here (wrong company, wrong date) are worse than
weak sentiment. The news pipeline already normalises and deduplicates articles (`retcom_market.news`: `normalize.py`,
`dedup.py`, uses `rapidfuzz`).

## Components
1. **NER** — find mentions of organisations, people, amounts, dates, products, regulators. Options: rules/gazetteers
   (fast, precise for known names), transformer token classifiers (`arxiv-1810.04805`-class), or LLM extraction with a schema.
2. **Entity resolution / linking** — map "Reliance", "RIL", "Reliance Industries Ltd." → `RELIANCE` / ISIN
   `INE002A01018`. Use an **alias table** built from exchange master files (company name, symbol, ISIN, BSE scrip code,
   former names) + fuzzy matching (`rapidfuzz`) + context disambiguation (sector, group). Ambiguous groups (Tata, Adani,
   Bajaj, HDFC entities) need the full legal name or explicit symbol; otherwise mark `unresolved`.
3. **Event extraction** — classify the event and fill slots with a typed schema (below).
4. **Relation extraction** — supplier/customer, subsidiary/parent, promoter group — feeds graph features.
5. **Temporal normalisation** — convert "Q2 FY27", "last quarter", "w.e.f. 1 Jan" to explicit dates; record the
   announcement timestamp from the exchange feed, not from the text.

## Event schema (example, Pydantic, strict)
```python
from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class Money(BaseModel):
    model_config = ConfigDict(extra="forbid")
    amount: Decimal
    currency: Literal["INR", "USD"]
    unit: Literal["unit", "lakh", "crore", "million", "billion"]


class CorporateEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    symbol: str = Field(pattern=r"^[A-Z0-9&\-]{1,20}$")
    event_type: Literal[
        "order_win",
        "results",
        "dividend",
        "buyback",
        "pledge_change",
        "management_change",
        "auditor_resignation",
        "rating_action",
        "m_and_a",
        "fund_raise",
        "regulatory_action",
        "other",
    ]
    first_seen_utc: datetime  # from our pipeline, timezone-aware
    effective_date: date | None = None
    value: Money | None = None  # e.g. order size
    counterparty: str | None = None
    evidence: str  # verbatim span
    source_tier: Literal["exchange_filing", "regulator", "wire", "media", "social"]
```
Money uses `Decimal` and an explicit unit; convert crore/lakh to rupees in one tested function (1 crore = 10^7,
1 lakh = 10^5 **[Fact]**).

## Practical pipeline (Retcom)
1. **Primary filings first:** NSE/BSE corporate announcements already carry the company identifier and a category —
   use them directly; NLP only refines the category and extracts fields from the attachment/PDF.
2. **Media news:** NER → alias-table match → if score < threshold or multiple candidates → LLM disambiguation with
   the candidate list provided (closed set, no free-form symbols) → else `unresolved` (never guess).
3. **Validation rules:** order value vs market cap sanity check (flag > 50% of mcap); dates not in the future beyond
   policy; amounts parse; symbol exists in the master on that date.
4. **Store** extracted events with `model_version`, `prompt_version`, and evidence span for audit.

## Evaluation
Per-component metrics on a labelled, time-split set: NER F1 by type; **linking accuracy** (top-1 symbol), coverage
(% resolved), and confusion among group companies; event-type macro-F1; slot-level exact match for amounts/dates.
Track `unresolved` rate over time (rises when new listings are missing from the alias table).

## Failure modes
Similar names across group companies; delisted/renamed companies; amounts with wrong unit (crore vs million);
dates in Indian fiscal-year notation; PDF tables with merged cells; LLM inventing a symbol not in the candidate list;
translated/regional-language news (not covered — `[Uncertain]` coverage).

## Alternatives
Commercial entity-linking APIs/datasets (licence cost); knowledge graphs (Wikidata) for aliases — check licence and
freshness; purely rule-based extraction for structured exchange XBRL (preferable where available).

## References
`arxiv-1810.04805`, Claude structured outputs (`doc-claude-structured`), `book-ir-manning`, Hugging Face token
classification docs (`lib-transformers`).

## Related
[Sentiment](financial-sentiment-and-finbert.md) · [Filings & calls](filings-earnings-calls-and-summarization.md) · [Event signals](news-relevance-credibility-and-event-signals.md) ·
[Graph RAG](../rag/advanced-rag-graph-agentic-multihop.md) · [Primary sources](../../news/primary-sources.md)

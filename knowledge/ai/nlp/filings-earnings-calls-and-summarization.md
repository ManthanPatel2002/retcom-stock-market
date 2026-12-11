---
id: ai.nlp.filings-earnings-calls-and-summarization
title: Financial Document Understanding — NSE/BSE/SEC Filings, Results, Earnings Calls, Earnings Surprise Extraction and Summarisation
domain: artificial-intelligence
subdomain: nlp
topics: [financial-document-understanding, filings-analysis, earnings-call-analysis, earnings-surprise, xbrl, pdf-parsing, table-extraction, summarization, llm-research]
markets: [IN, US]
asset_classes: [equity]
tech_stack: [anthropic, pydantic, pypdf, polars]
doc_type: how-to
sources: [doc-claude-citations, doc-claude-structured, ex-sec-edgar-api, arxiv-2307.03172, arxiv-2005.11401]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-06-12
version: 1.0.0
license: internal
reliability: medium
status: draft
agents: [fundamental-trader, news-trader, fundtech-trader, coding-agents]
related: [information-extraction-ner-events.md, ../rag/ingestion-parsing-chunking.md, ../rag/rag-evaluation-grounding-observability.md, ../../03-fundamental-analysis/quarterly-results.md, ../../03-fundamental-analysis/earnings-quality-red-flags.md, ../../us/filings-and-fundamentals.md, ../../19-events/results-season-playbook.md]
tags: [lodr, reg-30, reg-33, results-pdf, xbrl, 10-k, 10-q, 8-k, concall, transcript, guidance, surprise, summary, citations]
---

# Financial Document Understanding: Filings, Results, Earnings Calls

## Summary
Fundamental and news agents need **numbers and statements from primary documents**: quarterly results (SEBI LODR
Reg. 33), material disclosures (Reg. 30), shareholding patterns, annual reports, investor presentations, earnings-call
transcripts; for the US, 10-K/10-Q/8-K via EDGAR (`../../us/filings-and-fundamentals.md`). The reliable pattern is:
**structured data first (XBRL/exchange fields) → parse PDFs → LLM extraction into a strict schema → accounting-identity
validation → human-readable summary with citations**. Never let an LLM "remember" financials.

## Document types and best extraction route
| Document | Best route | Watch out |
|---|---|---|
| Results (India) | Exchange XBRL/structured filing where available; else PDF tables | Standalone vs consolidated; ₹ lakh vs crore; restated previous quarters; Q4 = annual audited with 60-day deadline (`../../03-fundamental-analysis/quarterly-results.md`) |
| Shareholding pattern, pledges | Exchange structured data | Quarter-end dates vs filing date |
| Announcements (Reg. 30) | Category field + attachment text | Scanned PDFs need OCR |
| Investor presentations | PDF text + LLM | Non-GAAP metrics, management framing |
| Earnings-call transcripts | Text (company website/exchange) | Speaker attribution; Q&A vs prepared remarks; licensing of third-party transcripts |
| US 10-K/10-Q/8-K | EDGAR APIs + XBRL company facts (`ex-sec-edgar-api`) | Fair-access rules (User-Agent, request rate) |

## Earnings surprise extraction
- **Surprise = actual − expected.** Retcom has no licensed analyst-consensus feed **[Fact — known data gap]**, so use
  **proxies**: YoY/QoQ growth vs the company's own trend, margin change vs trailing average, and management's prior
  guidance (extracted from previous calls). Label clearly "surprise vs own history", not "vs consensus".
- Standardised unexpected earnings (SUE) proxy: `(EPS_q − EPS_{q−4}) / std(EPS changes over 8 quarters)`.
- Extract guidance statements with type (revenue/margin/capex), direction (raise/maintain/cut), period, and quote.

## LLM extraction pattern
1. Parse → text + tables (keep page numbers). For PDFs, Claude accepts PDF `document` blocks directly and can return
   **citations** with page locations (`doc-claude-citations`); citations cannot be combined with structured output in
   the same request, so either (a) extract with structured output and verify numbers against parsed tables, or
   (b) run a cited summary request separately.
2. Extract into a strict schema (Pydantic, `extra="forbid"`): revenue, EBITDA, PAT, EPS, segment numbers, units,
   period, consolidated/standalone, page reference.
3. **Validate:** revenue − expenses ≈ PBT (tolerance), EPS × shares ≈ PAT, units consistent, period matches filing,
   sum of segments ≈ total. Fail closed: mismatches → `needs_review`, no score.
4. Summarise for agents with citations: what changed, why (management explanation), red flags, guidance — each claim
   linked to page/section.

## Earnings-call analysis
- Split prepared remarks vs Q&A; attribute speakers.
- Extract: guidance, demand commentary, margin drivers, capex, order book, one-offs, and **evasiveness markers**
  (non-answers to analyst questions) **[Opinion — weak evidence; use as a qualitative flag]**.
- Tone change vs previous call (same company) is more informative than absolute tone.
- Long transcripts: process by section; models use information in the middle of long contexts less reliably
  (`arxiv-2307.03172`), so prefer chunked extraction + aggregation over one giant prompt.

## Summarisation rules
- Extractive first (quotes), abstractive second; every number in a summary must trace to a cited source span.
- Fixed template per document type so summaries are comparable across quarters.
- State the document date and the `as_of`; mark anything not in the document as "not stated".

## Evaluation
Field-level exact match on a hand-verified set of 50–100 results filings (stratified by sector and format); identity
check pass rate; citation precision (does the cited page contain the number?); summary faithfulness (human review or an
LLM judge that only checks support, calibrated against human labels); latency/cost per filing.

## Failure modes
Mixing standalone and consolidated; unit errors (lakh vs crore); reading a previous-year column; OCR digit errors
(8↔3, 1↔7); LLM filling missing numbers; summarising management spin as fact; storing copyrighted transcripts
without rights.

## References
Claude citations and structured outputs docs, SEC EDGAR APIs, `arxiv-2307.03172` (long-context position effects),
`arxiv-2005.11401` (RAG).

## Related
[Extraction](information-extraction-ner-events.md) · [Ingestion & parsing](../rag/ingestion-parsing-chunking.md) · [Grounding & evaluation](../rag/rag-evaluation-grounding-observability.md) ·
[Quarterly results](../../03-fundamental-analysis/quarterly-results.md) · [Red flags](../../03-fundamental-analysis/earnings-quality-red-flags.md) · [US filings](../../us/filings-and-fundamentals.md) · [Results-season playbook](../../19-events/results-season-playbook.md)

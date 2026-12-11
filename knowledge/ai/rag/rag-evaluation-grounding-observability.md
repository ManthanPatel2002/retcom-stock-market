---
id: ai.rag.rag-evaluation-grounding-observability
title: RAG Evaluation, Citation Grounding, Hallucination Mitigation, Observability and Knowledge Freshness
domain: ai-engineering
subdomain: rag
topics: [retrieval-evaluation, rag-evaluation, citation-grounding, hallucination-mitigation, faithfulness, rag-observability, knowledge-freshness, golden-set, llm-as-judge]
markets: [global, IN]
asset_classes: [multi]
tech_stack: [ragas, anthropic, opentelemetry, mlflow, postgresql]
doc_type: how-to
sources: [arxiv-2309.15217, doc-claude-citations, doc-otel-genai, doc-mlflow3, lib-ragas, std-owasp-llm-top10, arxiv-2307.03172]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-06-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents, performance-reviewer]
related: [rag-architecture.md, retrieval-hybrid-reranking-query.md, ingestion-parsing-chunking.md, ../llms/local-inference-open-models-and-evaluation.md, ../governance/provenance-audit-and-security.md, ../../25-ai-ml/rag-for-financial-knowledge.md]
tags: [recall-at-k, mrr, ndcg, faithfulness, answer-relevance, context-precision, citation-check, number-check, staleness, traces, golden-questions]
---

# RAG Evaluation, Grounding, Observability, Freshness

## Summary
A RAG system is only trustworthy if it is **measured**: does retrieval find the right passages, is every claim
supported, are numbers correct, are stale values flagged, and does it refuse when the answer is not available? The
metric list in `../../25-ai-ml/rag-for-financial-knowledge.md` §6 is the target; this doc adds how to build the
golden set, the checks, and the observability.

## Golden set (build first)
- 150–300 questions across types: rules (lot size, STT, timings), concepts (IV rank), strategy (swing setups), US
  market, AI/engineering (this `ai/` tree), multi-hop, and **out-of-scope** (must refuse).
- For each: expected `chunk_id`s (one or more), expected key facts/numbers, and whether the answer depends on
  **[Changes often]** values.
- Written by humans (or LLM-drafted then human-verified); versioned in git; never used for tuning prompts without a
  held-out split (otherwise you overfit the eval).

## Metrics
| Layer | Metric | How |
|---|---|---|
| Retrieval | recall@k, MRR, nDCG@10 | Expected chunk ids vs retrieved ids |
| Context | context precision (share of retrieved chunks that are relevant) | Labels or LLM judge |
| Generation | **faithfulness** (claims supported by context), answer relevance | Claim extraction + support check (RAGAS-style metrics, `arxiv-2309.15217`) |
| Numbers | numeric exact match vs tool outputs / cited chunk | Deterministic code |
| Citations | citation precision (cited chunk contains the claim) and coverage (claims with a citation) | Deterministic + judge |
| Freshness | % answers using a value past `review_by` or [Changes often] without "as of" | Deterministic |
| Refusal | correct refusal rate on out-of-scope; false refusal rate | Labels |
| Cost/latency | tokens, $ per answer, p50/p95 latency | Traces |

**LLM-as-judge** must itself be validated: label 50–100 items by hand, measure agreement with the judge, and keep the
judge prompt + model version fixed in the eval record.

## Grounding and hallucination mitigation (in the request path)
1. **Constrain inputs:** retrieved chunks + tool results only; system prompt states the refusal rule.
2. **Structured output** with per-claim citations (`claims[] {text, citations[], kind}`).
3. **Native citations:** Claude's citations feature returns exact cited spans for supplied documents
   (`doc-claude-citations`); it cannot be combined with structured output in the same request — choose per use case.
4. **Post-checks in code:** every number in the answer appears in a tool result or a cited chunk (normalise
   ₹/crore/lakh/%); every citation id exists and was in the context; [Changes often] values carry an "as of" date.
   Failing answers → regenerate once with the failure reason, then fall back to "cannot answer reliably".
5. **Prompt-injection defence:** retrieved text is wrapped as data; instructions inside it are ignored; tool calls
   triggered by retrieved content require allow-listing (OWASP LLM01, `std-owasp-llm-top10`).
6. **Abstain over guess** — an honest "not in knowledge base" is a pass, not a failure.

## Python: deterministic number-grounding check
```python
import re
from decimal import Decimal, InvalidOperation

_NUM = re.compile(r"(?<![\w.])[-+]?\d[\d,]*(?:\.\d+)?")


def numbers_in(text: str) -> set[Decimal]:
    out: set[Decimal] = set()
    for m in _NUM.findall(text):
        try:
            out.add(Decimal(m.replace(",", "")))
        except InvalidOperation:
            continue
    return out


def ungrounded_numbers(answer: str, evidence_texts: list[str]) -> set[Decimal]:
    """Numbers in the answer that appear in no evidence text (tool outputs + cited chunks)."""
    evidence: set[Decimal] = set()
    for t in evidence_texts:
        evidence |= numbers_in(t)
    return numbers_in(answer) - evidence
```
(Derived numbers computed by code tools should be returned by the tool, so they appear in the evidence.)

## Observability
- Trace every request: query, rewritten queries, filters, retrieved ids + scores per stage, reranked ids, prompt
  version, model id, tokens, latency, output, validation results, user feedback.
- Standards/tools: OpenTelemetry GenAI semantic conventions (`doc-otel-genai`, spec still evolving — **[Changes
  often]**), MLflow 3 tracing (`doc-mlflow3`), or our own Postgres trace table to start (cheapest).
- **PII:** redact user identifiers in traces (repo rule: never log PII/tokens); keep traces for a fixed retention.
- Dashboards: recall@k on the nightly golden run, faithfulness trend, refusal rate, stale-answer rate, cost per day.

## Knowledge freshness
- Every doc has `last_verified` and `review_by`; `bin/kb check` warns on expired docs; retrieval down-ranks or flags them.
- Rules-type values come from dated rule records (`../../02-official-sources/rules-data-spec.md`), not prose.
- News and snapshots are time-stamped and never edited (`news/snapshots/` convention).
- A weekly job lists expiring docs for review (human), and the eval suite runs on every knowledge commit.

## Failure modes
Evaluating only on easy questions; tuning on the test set; trusting an unvalidated judge; missing negative (refusal)
cases; logging PII in traces; no alert when recall drops after an embedding/model change.

## References
`arxiv-2309.15217` (RAGAS, EACL 2024 demo), `doc-claude-citations`, `doc-otel-genai`, `doc-mlflow3`, `std-owasp-llm-top10`, `arxiv-2307.03172`.

## Related
[RAG architecture](rag-architecture.md) · [Retrieval](retrieval-hybrid-reranking-query.md) · [Ingestion](ingestion-parsing-chunking.md) ·
[LLM evaluation](../llms/local-inference-open-models-and-evaluation.md) · [Provenance & audit](../governance/provenance-audit-and-security.md) · [RAG policy](../../25-ai-ml/rag-for-financial-knowledge.md)

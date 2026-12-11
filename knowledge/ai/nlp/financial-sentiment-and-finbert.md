---
id: ai.nlp.financial-sentiment-and-finbert
title: Financial Sentiment Analysis — Lexicons, FinBERT-class Models and LLM Scoring
domain: artificial-intelligence
subdomain: nlp
topics: [financial-sentiment, finbert, loughran-mcdonald, financial-phrasebank, llm-sentiment, aspect-sentiment, sentiment-aggregation]
markets: [IN, US, global]
asset_classes: [equity, index]
tech_stack: [transformers, sentence-transformers, anthropic, polars]
doc_type: how-to
sources: [arxiv-1908.10063, paper-loughran-mcdonald-2011, arxiv-1307.5336, arxiv-1810.04805, lib-transformers, doc-claude-structured, arxiv-2303.17564]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-06-12
version: 1.0.0
license: internal
reliability: medium
status: draft
agents: [news-trader, fundamental-trader, coding-agents]
related: [information-extraction-ner-events.md, news-relevance-credibility-and-event-signals.md, ../deep-learning/transfer-learning-fine-tuning-lora.md, ../llms/prompting-structured-output-tool-calling.md, ../../news/news-impact-playbook.md]
tags: [sentiment, tone, polarity, lexicon, finbert, phrasebank, llm-judge, headline, aggregation, novelty]
---

# Financial Sentiment Analysis

## Summary
Sentiment models score text (headlines, announcements, earnings-call transcripts) as positive/negative/neutral for a
company. In finance, general-purpose sentiment fails: "liability", "tax", "cost" are neutral in filings; "beat
estimates" is positive; "pledge invoked" is very negative. Options, from cheapest to most capable: **finance lexicons**
(Loughran–McDonald `paper-loughran-mcdonald-2011`), **FinBERT-class encoders** fine-tuned on financial sentences
(`arxiv-1908.10063`, trained/evaluated on Financial PhraseBank `arxiv-1307.5336`), and **LLMs with structured output**.
Sentiment is a **feature**, not a trading signal by itself; what moves prices is **surprise relative to expectations**
(`../../news/news-impact-playbook.md`).

## Approaches compared
| Approach | Accuracy on finance text | Cost/latency | Explainability | Notes |
|---|---|---|---|---|
| Loughran–McDonald word lists | Low–medium | ~0 | High (word counts) | Built for US 10-Ks; misses negation and context. |
| FinBERT-class encoder | Medium–high on short sentences | Low (CPU ok for small models) | Medium | Trained on English financial news/sentences; Indian corporate jargon ("QIP", "OFS", "pledge", "SAST") may be weak **[Uncertain — evaluate]**. Check each checkpoint's licence. |
| LLM zero/few-shot with schema | High, handles context, entities, event types | Higher; rate limits | High if it must quote evidence | Must be grounded in the given text only; validate output. |
| Fine-tuned encoder on our labels | Highest for our distribution | Low at inference | Medium | Needs labelled Indian data (see transfer-learning doc). |

## Design rules for Retcom
1. **Entity-level, not document-level:** a headline about Company A beating Company B is positive for A, negative for B.
   Score per (document, entity).
2. **Aspect/event typing first:** results, guidance, order win, management change, regulatory action, pledge,
   auditor resignation, rating change, M&A. Event type often matters more than tone.
3. **Source tier and novelty:** primary filings (NSE/BSE) > wire services > media > social; repeated stories are not
   new information (dedup by first-seen time).
4. **Calibrated output:** store `label`, `score ∈ [−1, 1]`, `confidence`, `evidence_span` (quoted text), `model_version`.
5. **Aggregation:** decay-weighted sum per symbol over a window (e.g. half-life 1 day for intraday, 5 days for swing),
   capped per source to avoid flooding.

## Python: LLM sentiment with structured output (Claude, Pydantic)
```python
from typing import Literal
import anthropic
from pydantic import BaseModel, ConfigDict, Field


class EntitySentiment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    symbol: str
    event_type: Literal[
        "results",
        "guidance",
        "order_win",
        "management_change",
        "regulatory_action",
        "pledge",
        "auditor_change",
        "rating_change",
        "m_and_a",
        "other",
    ]
    sentiment: Literal["positive", "negative", "neutral"]
    score: float = Field(ge=-1, le=1)
    evidence: str  # exact quote from the input text


class Scored(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: list[EntitySentiment]


def score_announcement(
    client: anthropic.Anthropic, model_id: str, text: str, symbols: list[str]
) -> Scored:
    resp = client.messages.parse(
        model=model_id,  # from config, e.g. a Haiku/Sonnet-class model for bulk work
        max_tokens=2000,
        system="You score Indian stock-market announcements. Use ONLY the given text. "
        "Quote evidence verbatim. If the text does not concern a symbol, omit it.",
        messages=[{"role": "user", "content": f"Symbols: {symbols}\n\nText:\n{text}"}],
        output_format=Scored,
    )
    out = resp.parsed_output
    for it in out.items:  # post-validation: evidence must be in the text
        if it.evidence not in text or it.symbol not in symbols:
            raise ValueError("ungrounded output")
    return out
```
SDK call shape per the Claude API Python reference (structured outputs via `messages.parse`, `output_format`); model id
comes from configuration, never hardcoded (`../llms/model-provider-integration.md`). Treat the text as untrusted input
(prompt injection in scraped news) — see `../agentic-ai/durable-execution-hitl-evaluation-security.md`.

## Evaluation
- Hand-label 300–500 Indian announcements/headlines (stratified by event type), split by **time**; inter-annotator
  agreement (Cohen's κ) to know the ceiling.
- Metrics: macro-F1, per-event-type confusion, calibration of score/confidence, evidence-grounding rate.
- **Market validation:** abnormal return (vs Nifty/sector) over [t, t+1] and [t, t+5] by sentiment bucket, using
  the first-seen timestamp; event study per `../foundations/regression-and-econometrics.md`.
- Compare lexicon vs encoder vs LLM on the same set; pick the cheapest that meets the bar.

## Failure modes
Document-level scoring of multi-company news; using publish time instead of first-seen time; sentiment of already
priced-in news (e.g. results leaked/expected); LLM inventing facts or symbols; copyrighted full-text storage (store
headline, link, our derived fields; see licensing doc); model drift as language changes.

## References
`arxiv-1908.10063` (FinBERT — thesis/preprint), `paper-loughran-mcdonald-2011`, `arxiv-1307.5336` (Financial PhraseBank,
JASIST 2014), `arxiv-1810.04805` (BERT), `arxiv-2303.17564` (BloombergGPT — preprint), Claude structured outputs (`doc-claude-structured`).

## Related
[Entity/event extraction](information-extraction-ner-events.md) · [News relevance & signals](news-relevance-credibility-and-event-signals.md) ·
[Fine-tuning](../deep-learning/transfer-learning-fine-tuning-lora.md) · [Structured output](../llms/prompting-structured-output-tool-calling.md) · [News impact playbook](../../news/news-impact-playbook.md)

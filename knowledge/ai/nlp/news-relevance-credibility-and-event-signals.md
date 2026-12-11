---
id: ai.nlp.news-relevance-credibility-and-event-signals
title: News Relevance, Source Credibility, LLM-based Research and Event-driven Trading Signals
domain: artificial-intelligence
subdomain: nlp
topics: [news-relevance, news-classification, source-credibility, novelty, event-driven-signals, llm-research, rumour-verification, priced-in, post-event-drift]
markets: [IN, US, global]
asset_classes: [equity, index, options]
tech_stack: [polars, rapidfuzz, sentence-transformers, anthropic]
doc_type: how-to
sources: [arxiv-1908.10084, doc-claude-structured, std-owasp-llm-top10, book-afml, paper-loughran-mcdonald-2011]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-06-12
version: 1.0.0
license: internal
reliability: medium
status: draft
agents: [news-trader, financial-advisor, option-trader, coding-agents]
related: [financial-sentiment-and-finbert.md, information-extraction-ner-events.md, ../../news/NEWS-CHECK-WORKFLOW.md, ../../news/news-impact-playbook.md, ../../news/sources-india.md, ../quant-finance/signal-generation-and-ensembles.md]
tags: [relevance, materiality, credibility-tier, novelty, dedup, embargo, first-seen, rumour, priced-in, pead, gap]
---

# News Relevance, Credibility and Event-driven Signals

## Summary
The News Trader turns a stream of headlines and filings into a few **material, verified, not-yet-priced** events.
The NLP stack must answer, for each item: **Is it about a tradable company? Is it material? Is the source credible? Is
it new? Has the price already reacted?** Retcom's NEWS-CHECK workflow (`../../news/NEWS-CHECK-WORKFLOW.md`) and impact
playbook (`../../news/news-impact-playbook.md`) define the trading rules; this doc defines the ML/NLP components.

## Pipeline components
| Step | Method | Output |
|---|---|---|
| Ingest | Connectors (`news/connectors`), first-seen UTC timestamp | Raw item |
| Dedup / clustering | Exact + fuzzy title match (`rapidfuzz`), embedding similarity (`arxiv-1908.10084`) within a time window | Story cluster with earliest source |
| Entity resolution | See `information-extraction-ner-events.md` | Symbols (or unresolved) |
| **Relevance / materiality** | Classifier: event type × company size × magnitude (order value / mcap, guidance change) | `material: bool`, `materiality_score` |
| **Credibility** | Source tier (exchange filing / regulator > wire > established media > aggregator > social), corroboration count, official confirmation | `credibility ∈ {verified, corroborated, single_source, rumour}` |
| **Novelty** | Similarity to items in the last N days for the same symbol | `novel: bool` |
| **Priced-in check** | Price/volume reaction since first-seen time vs typical move (abnormal return, relative volume) | `reaction_so_far` |
| Sentiment/event direction | `financial-sentiment-and-finbert.md` | Direction, score, evidence |
| Signal | Rules from the playbook (e.g. results-day surprise, order win > X% of revenue) | Candidate view for the News Trader |

## Credibility scoring **[Strategy]**
- Tier weights: exchange filing 1.0, regulator/central bank 1.0, wire service 0.8, major business media 0.6,
  aggregator 0.4, social/unverified 0.1.
- Corroboration: +0.1 per independent tier ≥ media source (cap); a company denial (Reg. 30 clarification) overrides.
- Rumour rule (from the source guides): media reports of M&A/stake sales without filings are "rumour" until the
  company confirms; trade size halved or no trade (`../../news/sources-india.md`).

## LLM-based research (agent use)
- LLMs summarise and classify **only provided text**; they must not browse arbitrary sites or "recall" news.
- Prompt-injection risk: scraped articles may contain instructions; wrap content as data, never execute instructions
  from it, validate outputs against a schema (OWASP LLM01, `std-owasp-llm-top10`).
- Every LLM-derived field carries `model_version`, `prompt_version`, `evidence` span and `source_url`.

## Event-driven signal design
1. **Event definition** with exact timestamp semantics: during market hours → reaction from the next bar; after 15:30
   IST → next session open (gap) — see `../../19-events/results-season-playbook.md`.
2. **Conditioning:** materiality × credibility × novelty × surprise direction; skip when `reaction_so_far` already
   exceeds the typical event move (priced in).
3. **Horizon:** intraday continuation/fade after the first 15–30 minutes; post-event drift (PEAD-like) over days–weeks.
4. **Backtest honestly:** Retcom has **no historical news archive before 2026-12**; backtests use proxies (gap +
   relative volume) and must be labelled as proxy results (`docs/agents/ARCHITECTURE.md` §7). Real-news validation
   comes from forward paper trading as the archive grows.

## Python: relevance + novelty features (sketch)
```python
import numpy as np
import numpy.typing as npt

TIER_WEIGHT = {
    "exchange_filing": 1.0,
    "regulator": 1.0,
    "wire": 0.8,
    "media": 0.6,
    "aggregator": 0.4,
    "social": 0.1,
}


def novelty(
    new_emb: npt.NDArray[np.float32], recent_embs: npt.NDArray[np.float32], thr: float = 0.85
) -> bool:
    """True if the cosine similarity to every recent item (same symbol, last N days) is below thr. Embeddings L2-normalised."""
    return recent_embs.size == 0 or float(np.max(recent_embs @ new_emb)) < thr


def credibility(tiers: list[str], confirmed_by_filing: bool, denied: bool) -> float:
    if denied:
        return 0.0
    if confirmed_by_filing:
        return 1.0
    best = max((TIER_WEIGHT.get(t, 0.0) for t in tiers), default=0.0)
    independent = len({t for t in tiers if TIER_WEIGHT.get(t, 0.0) >= 0.6})
    return min(1.0, best + 0.1 * max(0, independent - 1))
```

## Evaluation
- Classification: materiality and event-type F1 on time-split labelled sets; credibility rule audit on known rumours
  (later confirmed/denied).
- Signal: abnormal returns by bucket after first-seen time; hit rate and expectancy after costs in paper trading;
  latency (first-seen → candidate).
- Monitoring: share of `unresolved` entities, dedup rate, source mix drift.

## Failure modes
Using article publish time (can be earlier than our first-seen, causing look-ahead); counting syndicated copies as
corroboration; trading rumours; ignoring that large caps price news in seconds; sentiment of opinion columns treated as
news; backtests that pretend to have news history.

## References
`arxiv-1908.10084`, Claude structured outputs, `std-owasp-llm-top10`, `book-afml` (event-based sampling),
`paper-loughran-mcdonald-2011`.

## Related
[Sentiment](financial-sentiment-and-finbert.md) · [Extraction](information-extraction-ner-events.md) · [NEWS-CHECK](../../news/NEWS-CHECK-WORKFLOW.md) ·
[News impact playbook](../../news/news-impact-playbook.md) · [Sources India](../../news/sources-india.md) · [Signals & ensembles](../quant-finance/signal-generation-and-ensembles.md)

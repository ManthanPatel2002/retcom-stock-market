---
id: ai.llms.transformers-and-foundation-models
title: Transformer Architecture and Foundation Models (what an engineer needs to know)
domain: artificial-intelligence
subdomain: llms
topics: [transformer-architecture, foundation-models, tokenization, context-window, pretraining, instruction-tuning, rlhf, reasoning-models, multimodal, financial-llms]
markets: [global]
asset_classes: [multi]
tech_stack: [anthropic, openai, google-genai, transformers]
doc_type: concept
sources: [arxiv-1706.03762, arxiv-1810.04805, arxiv-2201.11903, arxiv-2307.03172, arxiv-2303.17564, arxiv-2306.06031, doc-claude-models]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-06-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents]
related: [prompting-structured-output-tool-calling.md, model-provider-integration.md, local-inference-open-models-and-evaluation.md, ../deep-learning/sequence-models-and-transformers.md, ../deep-learning/transfer-learning-fine-tuning-lora.md]
tags: [llm, decoder-only, tokens, kv-cache, context, temperature, hallucination, knowledge-cutoff, bloomberggpt, fingpt]
---

# Transformer Architecture and Foundation Models

## Summary
Large language models (LLMs) are **decoder-only transformers** (`arxiv-1706.03762`) pretrained to predict the next
token on huge text corpora, then **instruction-tuned** and aligned with human/AI feedback. Frontier models add
**reasoning** (extended/adaptive thinking), **tool use**, **vision/PDF input**, and very long contexts. For Retcom
the key engineering facts are: LLMs have a **knowledge cutoff** and **no access to live data** unless given tools;
they can **hallucinate** fluent but false statements; their behaviour depends on **model version**; and every capability
claim must be checked against current provider docs because they change monthly **[Changes often]**.

## How it works (essentials)
- **Tokenisation:** text → subword tokens. Costs, limits and latency are in tokens. Indian names, ₹ symbols and
  Hindi text may tokenise into more tokens than English. Different model families use different tokenizers — count
  with the provider's token-counting endpoint, not a heuristic.
- **Self-attention** mixes information across positions; **causal masking** makes generation left-to-right.
- **Context window:** maximum tokens of input + output per request (now up to ~1M tokens for some models — check the
  Models API). Long context ≠ perfect use: retrieval quality and position still matter (`arxiv-2307.03172`).
- **Decoding:** the model samples tokens; some current models no longer accept sampling parameters such as
  `temperature` (Claude's 2026 API versions reject them on current models — see `model-provider-integration.md`).
  Determinism is never guaranteed → design for validation, not exact reproduction.
- **Reasoning ("thinking"):** models can spend tokens on internal reasoning before answering
  (chain-of-thought prompting `arxiv-2201.11903` was the precursor). Controlled by provider-specific parameters
  (effort levels, thinking modes); more reasoning = more cost/latency.
- **Encoders vs decoders:** BERT-style encoders (`arxiv-1810.04805`) are better/cheaper for classification and
  embeddings; decoders for generation, extraction with schemas, and agents.

## Foundation-model landscape (categories, not a ranking)
| Category | Examples (as of 2026-12) | Use in Retcom |
|---|---|---|
| Hosted frontier models | Anthropic Claude, OpenAI, Google Gemini, DeepSeek | Agents (Claude Code agents run on Claude today), research summaries, extraction |
| Open-weight models | Families published on Hugging Face (various licences) | Local/private inference, fine-tuning experiments |
| Finance-specific LLMs | BloombergGPT (`arxiv-2303.17564`, preprint, not released), FinGPT (`arxiv-2306.06031`, workshop) | Mostly research; general frontier models + RAG usually suffice **[Opinion]** |
| Small encoders | FinBERT-class, sentence-embedding models | Classification, embeddings (cheap, CPU) |

## What LLMs should and should not do in Retcom
| Do | Do not |
|---|---|
| Read filings/news provided to them and extract into schemas | Provide prices, levels, quantities from memory |
| Explain rules and strategies with citations to the KB | Decide trades without the rule engine, risk engine and gates |
| Summarise agent reports and conflicts for the user | Compute money values (code does it, in Decimal) |
| Classify events, sentiment, materiality | Browse arbitrary web pages in the request path |
| Draft strategy hypotheses for the logged lifecycle | Promote/approve strategies (user only) |

## Failure modes
Hallucinated facts/citations; stale knowledge (cutoff); over-confidence; prompt injection from inputs; inconsistency
across runs; silent behaviour change after a model upgrade (pin model ids, re-run evals before switching); refusals
on borderline finance content (handle `refusal` stop reasons).

## References
`arxiv-1706.03762`, `arxiv-1810.04805`, `arxiv-2201.11903`, `arxiv-2307.03172`, `arxiv-2303.17564`, `arxiv-2306.06031`, Claude models overview (`doc-claude-models`).

## Related
[Prompting & tools](prompting-structured-output-tool-calling.md) · [Provider integration](model-provider-integration.md) · [Local/open models & eval](local-inference-open-models-and-evaluation.md) ·
[Sequence models](../deep-learning/sequence-models-and-transformers.md) · [Fine-tuning](../deep-learning/transfer-learning-fine-tuning-lora.md)

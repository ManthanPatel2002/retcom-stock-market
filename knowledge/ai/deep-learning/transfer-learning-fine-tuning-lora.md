---
id: ai.deep-learning.transfer-learning-fine-tuning-lora
title: Transfer Learning, Fine-tuning, LoRA and Parameter-efficient Fine-tuning (PEFT)
domain: artificial-intelligence
subdomain: deep-learning
topics: [transfer-learning, fine-tuning, lora, qlora, peft, instruction-tuning, domain-adaptation, catastrophic-forgetting]
markets: [global, IN]
asset_classes: [multi]
tech_stack: [transformers, peft, pytorch]
doc_type: how-to
sources: [arxiv-2106.09685, arxiv-2305.14314, arxiv-1810.04805, arxiv-1908.10063, lib-transformers, lib-peft, doc-hf-hub]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-06-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents]
related: [../nlp/financial-sentiment-and-finbert.md, ../llms/local-inference-open-models-and-evaluation.md, ../llms/prompting-structured-output-tool-calling.md, ../governance/regulation-licensing-and-authorization.md]
tags: [finetune, adapter, low-rank, 4-bit, nf4, sft, domain-shift, model-licence, hugging-face]
---

# Transfer Learning, Fine-tuning, LoRA and PEFT

## Summary
**Transfer learning** reuses a model pretrained on large data and adapts it to our task. For Retcom this mainly means
**text models**: fine-tuning a small encoder (BERT/FinBERT-class) to classify Indian corporate announcements, or
adapting an open LLM to our output format. **LoRA** (`arxiv-2106.09685`) trains small low-rank adapter matrices instead
of all weights; **QLoRA** (`arxiv-2305.14314`) does it on a 4-bit quantised base model, so 7B-class models can be
adapted on a single GPU. **Default order of preference:** prompting with examples → retrieval (RAG) → fine-tune a small
classifier → LoRA on an open LLM. Fine-tune only when prompting cannot meet accuracy, cost or latency targets on a
labelled evaluation set.

## Core concepts
- **Feature extraction:** freeze the pretrained model, train a small head on its embeddings (cheapest; strong baseline).
- **Full fine-tuning:** update all weights; best accuracy for small encoders; risk of catastrophic forgetting.
- **Domain-adaptive pretraining:** continue masked-language-model training on in-domain text (FinBERT did this on
  financial text, `arxiv-1908.10063` — a thesis/preprint).
- **Instruction / supervised fine-tuning (SFT)** of LLMs on (prompt, ideal response) pairs.
- **LoRA:** for a weight W (d×k), learn `ΔW = B A` with rank r ≪ min(d,k); W stays frozen; `h = Wx + (α/r) B A x`.
  Trainable parameters drop by orders of magnitude; adapters can be swapped per task.
- **QLoRA:** 4-bit NormalFloat quantisation of the frozen base + LoRA adapters + paged optimisers.
- **PEFT library** (`lib-peft`, 0.22.0 checked 2026-12-12) implements LoRA and related methods for Hugging Face models.

## When fine-tuning helps in Retcom
| Task | Default approach | Fine-tune when |
|---|---|---|
| Announcement type classification (results, order win, pledge, auditor resignation...) | Rules on NSE/BSE category fields + LLM zero/few-shot with schema | > ~1k labelled examples and LLM cost/latency too high for every filing → fine-tune a small encoder |
| Financial sentiment of headlines | FinBERT-class model or LLM | Indian-English headlines underperform on an eval set → fine-tune on our labels |
| Structured extraction from results PDFs | LLM with structured output + validation rules | Rarely; prefer better parsing + prompts |
| Agent reasoning/report writing | Hosted frontier model with prompts + tools | Not recommended (expensive, hard to evaluate, licences) |

## Python sketch (LoRA on a sequence classifier — verify APIs against current docs)
```python
from peft import LoraConfig, get_peft_model
from transformers import AutoModelForSequenceClassification, AutoTokenizer

BASE = "ProsusAI/finbert"  # example base; check the model card and licence before use
tok = AutoTokenizer.from_pretrained(BASE)
model = AutoModelForSequenceClassification.from_pretrained(BASE, num_labels=3)
cfg = LoraConfig(
    r=8, lora_alpha=16, lora_dropout=0.1, target_modules=["query", "value"], task_type="SEQ_CLS"
)
model = get_peft_model(model, cfg)
model.print_trainable_parameters()  # sanity check: a small fraction of all parameters
# train with transformers.Trainer on time-split train/validation sets; evaluate on a later, untouched test set
```
`target_modules` names depend on the architecture — inspect `model.named_modules()`.

## Evaluation
- Labelled test set **from a later period** than training (news vocabulary drifts: new companies, new schemes).
- Macro-F1 per class, confusion matrix, calibration; compare with the zero-shot LLM and with the un-tuned base model.
- Downstream: does the tuned classifier improve the news-strategy signal OOS?
- Regression tests on a fixed golden set every time the adapter is retrained.

## Failure modes
Training on labels produced by an LLM without human review (copies its errors); label leakage via duplicates across
splits (same story from two outlets); overfitting small datasets; forgetting general language; **licence violations**
(some model weights forbid commercial use or impose acceptable-use terms — read the model card and licence, record it
in the source registry); training data containing copyrighted full-text news.

## Production considerations
Serve adapters with the base model (merge for speed or load dynamically); pin base model revision (commit hash on the
Hub); record dataset snapshot, base revision, adapter hash and metrics in the model registry
(`../mlops/data-pipelines-tracking-and-registry.md`). GPU is not available on the current deployment target (free Oracle
VM) **[Uncertain — check deploy plan]** → small CPU-friendly encoders or hosted APIs are more realistic.

## References
`arxiv-2106.09685`, `arxiv-2305.14314`, `arxiv-1810.04805`, `arxiv-1908.10063`, Hugging Face Transformers/PEFT/Hub docs.

## Related
[Financial sentiment](../nlp/financial-sentiment-and-finbert.md) · [Local/open models](../llms/local-inference-open-models-and-evaluation.md) ·
[Prompting & structured output](../llms/prompting-structured-output-tool-calling.md) · [Licensing](../governance/regulation-licensing-and-authorization.md)

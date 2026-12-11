---
id: ai.llms.local-inference-open-models-and-evaluation
title: Local Inference, Open-weight Models, LLM Fine-tuning Options and LLM/Model Evaluation
domain: ai-engineering
subdomain: llms
topics: [local-inference, open-source-models, open-weight-models, quantization, ollama, hugging-face, fine-tuning, lora, model-evaluation, llm-as-judge, eval-sets, regression-testing]
markets: [global]
asset_classes: [multi]
tech_stack: [ollama, transformers, peft, anthropic, mlflow]
doc_type: how-to
sources: [doc-ollama-openai, doc-ollama-structured, lib-ollama, lib-transformers, doc-hf-hub, arxiv-2106.09685, arxiv-2305.14314, arxiv-2309.15217, doc-mlflow3]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-06-12
version: 1.0.0
license: internal
reliability: medium
status: draft
agents: [coding-agents]
related: [model-provider-integration.md, ../deep-learning/transfer-learning-fine-tuning-lora.md, ../rag/rag-evaluation-grounding-observability.md, ../agentic-ai/durable-execution-hitl-evaluation-security.md, ../governance/regulation-licensing-and-authorization.md]
tags: [gguf, quantised, cpu-inference, vram, privacy, model-card, licence, golden-set, judge-calibration, pass-rate, a-b]
---

# Local Inference, Open-weight Models, and LLM Evaluation

## Summary
**Local inference** (Ollama, llama.cpp-class runtimes, Hugging Face `transformers`) keeps data on our machines and
removes per-token cost, at the price of hardware, lower capability than frontier hosted models, and our own operations.
For Retcom, local models fit **bulk, low-risk text tasks** (deduplication, simple classification, embeddings) and
**privacy-sensitive experiments**; agent leadership and complex extraction stay on hosted frontier models until evals
prove otherwise **[Strategy]**. Whatever the model, **evaluation decides** — never model reputation.

## Local inference options
| Option | What | Pros | Cons |
|---|---|---|---|
| **Ollama** (0.6.5 client; server separate) | Model runner with OpenAI-compatible API at `localhost:11434/v1` | One-command setup; tools/JSON mode; embeddings endpoint | Schema adherence varies by model; GPU strongly preferred |
| llama.cpp-class runtimes | C/C++ inference for quantised (GGUF) models | CPU-friendly, small footprint | Lower throughput; tuning |
| **HF `transformers`** (5.27.1) | Load models in Python | Full control; fine-tuning path | Heavy dependencies; GPU for anything large |
| Dedicated servers (vLLM-class) | High-throughput serving | Batching, speed | Needs GPU ops **[not evaluated here]** |

**Hardware reality:** the planned deployment is a free-tier VM (`retcom-deploy-free` plan) — no GPU **[Uncertain —
confirm]**. Only small quantised models (a few billion parameters) are practical on CPU, with seconds per response.
Keep local LLMs out of latency-critical intraday paths.

**Quantisation:** 4/5/8-bit weights cut memory roughly proportionally with some quality loss; evaluate the quantised
model you will actually run.

## Open-weight model governance
- Read the **model card and licence** (some forbid commercial use, impose acceptable-use policies, or require
  attribution); record model id, revision hash, licence and intended use in the source registry.
- Pin revisions; scan downloaded artefacts (prefer `safetensors`; never load pickled weights from untrusted sources —
  pickle executes code, repo security rule).
- Check training-data disclosures where available for contamination with our eval set (rare but possible for public
  benchmarks).

## Fine-tuning options (summary)
Prompting + RAG first; then fine-tune a small encoder; LoRA/QLoRA (`arxiv-2106.09685`, `arxiv-2305.14314`) on an
open LLM only with a labelled dataset and a GPU budget. Details: `../deep-learning/transfer-learning-fine-tuning-lora.md`.

## LLM / model evaluation (applies to hosted and local)
1. **Define the task contract:** inputs, output schema, what "correct" means, unacceptable errors (e.g. wrong symbol,
   invented number).
2. **Eval set:** 100–500 real, time-split examples with labels; include hard and abstain cases; version it.
3. **Metrics by task type:** classification → F1/confusion; extraction → field exact match; generation → faithfulness,
   completeness, citation precision; agents → task success, tool-call accuracy, steps, cost (see agent evaluation).
4. **Deterministic checks first** (schema, numbers grounded, symbols valid), **LLM-as-judge second** — calibrated
   against human labels (agreement ≥ ~80% before trusting it), judge model and prompt pinned.
5. **Compare candidates on the same set:** quality, latency p50/p95, cost per 1k items, failure types.
6. **Regression gate:** every model/prompt change re-runs the suite; block rollout if critical metrics drop beyond a
   threshold. Log results with versions (MLflow 3 has GenAI evaluation and tracing, `doc-mlflow3`; a Postgres table
   is enough to start).
7. **Online monitoring:** sample production outputs for human review weekly; track drift in label distributions.

## Python: minimal eval runner (task-agnostic)
```python
import json
from collections.abc import Callable
from pathlib import Path


def run_eval(
    cases_path: Path,
    predict: Callable[[dict], dict],
    score: Callable[[dict, dict], dict[str, float]],
) -> dict[str, float]:
    """cases: JSONL with {"input": ..., "expected": ...}. Returns mean of each metric."""
    totals: dict[str, float] = {}
    n = 0
    for line in cases_path.read_text(encoding="utf-8").splitlines():
        case = json.loads(line)
        got = predict(case["input"])
        for k, v in score(got, case["expected"]).items():
            totals[k] = totals.get(k, 0.0) + v
        n += 1
    if n == 0:
        raise ValueError("empty eval set")
    return {k: v / n for k, v in totals.items()}
```

## Failure modes
Choosing a model from public leaderboards; evaluating on examples used in prompt design; uncalibrated judges; tiny
eval sets; ignoring cost/latency; licence violations; loading untrusted pickled weights.

## References
Ollama docs, Hugging Face Transformers/Hub docs, `arxiv-2106.09685`, `arxiv-2305.14314`, `arxiv-2309.15217`, MLflow 3 docs.

## Related
[Provider integration](model-provider-integration.md) · [Fine-tuning](../deep-learning/transfer-learning-fine-tuning-lora.md) · [RAG evaluation](../rag/rag-evaluation-grounding-observability.md) ·
[Agent evaluation & security](../agentic-ai/durable-execution-hitl-evaluation-security.md) · [Licensing](../governance/regulation-licensing-and-authorization.md)

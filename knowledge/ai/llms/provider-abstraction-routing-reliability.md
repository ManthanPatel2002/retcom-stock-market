---
id: ai.llms.provider-abstraction-routing-reliability
title: Provider Abstraction, Model Routing, Fallbacks, Streaming, Token/Cost/Latency Management, Rate Limits, Retries and Error Handling
domain: ai-engineering
subdomain: llms
topics: [provider-abstraction, model-routing, fallback-models, streaming, token-usage, cost-optimization, latency-management, rate-limiting, retry-mechanisms, api-error-handling, circuit-breaker, caching]
markets: [global]
asset_classes: [multi]
tech_stack: [httpx, pydantic, redis, anthropic, openai, google-genai]
doc_type: how-to
sources: [doc-claude-prompt-caching, doc-claude-batch, lib-anthropic, lib-openai, doc-otel-genai, std-owasp-llm-top10]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-06-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents]
related: [model-provider-integration.md, prompting-structured-output-tool-calling.md, ../agentic-ai/durable-execution-hitl-evaluation-security.md, ../mlops/model-serving-and-deployment.md, ../frameworks/framework-selection.md]
tags: [interface, protocol, adapter, router, fallback-chain, backoff, jitter, 429, 529, timeout, budget, token-bucket, semantic-cache, batch]
---

# Provider Abstraction, Routing and Reliability

## Summary
LLM calls are slow, rate-limited, sometimes failing, and cost money per token. Wrap them in **one small internal
interface** with: typed requests/responses, per-route model selection from config, timeouts, bounded retries with
backoff, a fallback chain, token/cost accounting, budgets, caching, and tracing. Keep it thin — the official SDKs already
handle many details (Anthropic's SDK retries 2× and has typed errors). Avoid heavy frameworks for this unless they are
already in use (`../frameworks/framework-selection.md`).

## Interface design (minimal)
```python
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol, TypeVar
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


@dataclass(frozen=True)
class LLMUsage:
    provider: str
    model: str
    input_tokens: int
    output_tokens: int
    cached_input_tokens: int
    cost_usd: Decimal  # computed from a dated price table in config, not hardcoded
    latency_ms: int


class StructuredLLM(Protocol):
    def generate(
        self,
        *,
        route: str,
        system: str,
        user: str,
        schema: type[T],
        max_output_tokens: int,
        timeout_s: float,
    ) -> tuple[T, LLMUsage]: ...
```
One adapter per provider implements `generate` using the provider's native structured-output feature and translates
errors into a small set of internal exceptions: `RateLimited(retry_after)`, `Transient`, `InvalidRequest`, `Refused`,
`OutputInvalid`, `BudgetExceeded`.

## Routing
- **Route = task** (`extract_results`, `classify_news`, `summarise_run`, `judge_eval`), each with a primary model,
  fallback list, effort/reasoning setting, max tokens and timeout in config.
- **Static routing by task** is simpler and more auditable than dynamic "smart" routers **[Strategy]**: cheap fast
  models for bulk classification; stronger models for complex extraction and agent leadership.
- **Escalation:** on `OutputInvalid` after one repair attempt, escalate to the stronger model once; on `Refused`, log
  and route to the fallback or a human queue.
- Caches are model-specific (prompt caching); switching models mid-conversation loses cache benefits.

## Reliability
| Problem | Handling |
|---|---|
| Timeouts | Explicit connect/read timeouts per route; streaming for long outputs (keeps the connection alive, shows progress). |
| 429 rate limit | Honour `retry-after`; exponential backoff with full jitter; cap attempts (e.g. 3); client-side token bucket per provider (Redis-backed if multiple workers). |
| 5xx / overloaded | Retry with backoff; then fallback provider/model. |
| 4xx invalid request | Do not retry; log the request shape (without secrets/PII); alert. |
| Refusal | Do not retry the same prompt blindly; fallback or human review. |
| Invalid output | One repair turn ("your output failed validation: <errors>"), then escalate/abandon. |
| Provider outage | **Circuit breaker:** after N failures in a window, skip the provider for a cool-down. |
| Partial stream | Treat as failure unless the final message completed; idempotent re-run. |
Do not stack retry layers (SDK retries × your retries × framework retries = retry storms). Configure one layer.

## Token, cost and latency management
- Count tokens with the provider's counting endpoint for estimates; record actual usage from responses.
- **Prompt caching:** stable prefix (system + tools + static context) first; dynamic content last; verify cache-read
  tokens > 0 on repeated calls (`doc-claude-prompt-caching`).
- **Batch APIs** for non-urgent bulk work (EOD filing extraction, weekly reviews) at reduced cost (`doc-claude-batch`).
- **Right-size context:** retrieve and compress instead of stuffing documents; summarise long tool outputs in code.
- **Effort/reasoning level per route**; lower for classification.
- **Budgets:** per-run and per-day spend caps; a run that would exceed the cap stops with a clear status (never silently
  degrade quality without logging).
- **Response cache** (exact-match on prompt hash + model + prompt version) for deterministic tasks such as classifying
  the same filing twice; semantic caching is risky for finance (similar ≠ same) **[Strategy]**.
- Latency: parallelise independent calls (asyncio with a semaphore), stream user-facing text, choose faster models for
  interactive paths, pre-compute at EOD.

## Python: bounded retry with jitter around a call (one retry layer)
```python
import random
import time
from collections.abc import Callable
from typing import TypeVar

R = TypeVar("R")


class RateLimited(Exception):
    def __init__(self, retry_after_s: float | None) -> None:
        super().__init__("rate limited")
        self.retry_after_s = retry_after_s


class Transient(Exception): ...


def call_with_retry(
    fn: Callable[[], R], attempts: int = 3, base_s: float = 1.0, cap_s: float = 30.0
) -> R:
    for i in range(attempts):
        try:
            return fn()
        except RateLimited as e:
            wait = (
                e.retry_after_s
                if e.retry_after_s is not None
                else random.uniform(0, min(cap_s, base_s * 2**i))
            )
        except Transient:
            wait = random.uniform(0, min(cap_s, base_s * 2**i))
        if i == attempts - 1:
            raise
        time.sleep(wait)
    raise AssertionError("unreachable")
```
(If the provider SDK already retries, set its `max_retries=0` for routes wrapped this way.)

## Observability
Log per call: route, provider, model, prompt version, tokens (input/cached/output), cost, latency, retries, fallback
used, validation result, run_id. OpenTelemetry GenAI conventions (`doc-otel-genai`) give standard attribute names.
Never log raw prompts that may contain PII; hash or redact.

## Security
API keys only from env; separate keys per environment; least-privilege workspace keys; spend limits at the provider;
treat model output as untrusted (OWASP LLM Top 10: improper output handling, `std-owasp-llm-top10`).

## Failure modes
Hardcoded model ids; unbounded retries; silent fallback to a weaker model for decisions that matter; cost blow-ups
from loops; sending temperature to models that reject it; caches keyed without prompt version (stale answers after a
prompt change).

## References
Claude prompt caching and batch docs, SDK docs (`lib-anthropic`, `lib-openai`), `doc-otel-genai`, `std-owasp-llm-top10`.

## Related
[Provider integration](model-provider-integration.md) · [Prompting & tools](prompting-structured-output-tool-calling.md) · [Durable execution](../agentic-ai/durable-execution-hitl-evaluation-security.md) ·
[Serving](../mlops/model-serving-and-deployment.md) · [Framework selection](../frameworks/framework-selection.md)

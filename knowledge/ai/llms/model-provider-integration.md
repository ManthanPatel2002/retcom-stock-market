---
id: ai.llms.model-provider-integration
title: Model Provider Integration — Anthropic Claude, OpenAI, Google Gemini, DeepSeek, Hugging Face, Ollama (verified 2026-12-12)
domain: ai-engineering
subdomain: llms
topics: [model-apis, anthropic-claude, openai, google-gemini, deepseek, hugging-face, ollama, sdk, streaming, structured-output, tool-calling, authentication]
markets: [global]
asset_classes: [multi]
tech_stack: [anthropic, openai, google-genai, transformers, ollama, httpx, pydantic]
doc_type: reference
sources: [doc-claude-models, doc-claude-structured, doc-claude-tool-use, doc-claude-prompt-caching, doc-claude-batch, lib-anthropic, doc-openai-structured, doc-openai-function-calling, lib-openai, doc-gemini-structured, doc-gemini-function-calling, lib-google-genai, doc-deepseek-api, doc-ollama-openai, doc-ollama-structured, lib-ollama, lib-transformers, doc-hf-hub]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-03-12
version: 1.0.0
license: internal
reliability: medium
status: draft
agents: [coding-agents]
related: [provider-abstraction-routing-reliability.md, prompting-structured-output-tool-calling.md, local-inference-open-models-and-evaluation.md, ../governance/provenance-audit-and-security.md, ../governance/regulation-licensing-and-authorization.md]
tags: [claude, anthropic-sdk, messages-api, opus, sonnet, haiku, responses-api, gemini, interactions-api, deepseek, openai-compatible, ollama, hf-hub, model-ids, changes-often]
---

# Model Provider Integration (verified 2026-12-12)

> **[Changes often]** Model names, prices, parameters and SDK methods change monthly. Everything below was checked on
> **2026-12-12** against official docs or SDK references (see `sources`). Before writing code: check the installed SDK
> version, read the provider's current docs, and load model ids from **configuration**, never hardcode them.

## Summary
Retcom's agents run on **Anthropic Claude** today (Claude Code agents with `model: opus` / `sonnet` aliases in
`claude/agents/*.md`). Any API-based LLM feature in Python code (extraction, sentiment, summaries) should go through a
small **provider interface** (`provider-abstraction-routing-reliability.md`) so models can be swapped or used as
fallbacks. Secrets come from env vars / `.env` only; never in code, logs or frontend bundles.

## SDK versions on PyPI (checked 2026-12-12; none installed in `stock-market` today)
`anthropic` 2.20.0 · `openai` 3.66.0 · `google-genai` 3.9.0 · `ollama` 0.6.5 · `transformers` 5.27.1.

## Anthropic Claude
- **Client:** `anthropic.Anthropic()` reads credentials from the environment (`ANTHROPIC_API_KEY`, or a profile created
  by `ant auth login`). Endpoint: Messages API (`client.messages.create`). Async client: `AsyncAnthropic`.
- **Current models (Anthropic docs snapshot cached 2026-11-03):** Claude Opus 5.5 (`claude-opus-5-5`, 1M context,
  $4/$20 per M input/output tokens), Claude Sonnet 5.5 (`claude-sonnet-5-5`, $2/$10), Claude Haiku 5.5
  (`claude-haiku-5-5`, $0.10/$0.50 up to 100K-token prompts), plus Fable 5.x (most capable, higher price). Use exact ids
  without date suffixes; discover capabilities via the Models API (`client.models.retrieve(id)` → `max_input_tokens`,
  `max_tokens`, `capabilities`). **[Changes often]**
- **Reasoning:** adaptive thinking (`thinking={"type": "adaptive"}`) with `output_config={"effort": "low"|"medium"|"high"|"xhigh"|"max"}`.
  On Opus 5.5 thinking cannot be disabled (default effort `medium`); `budget_tokens` is rejected on current models.
- **Sampling params:** `temperature`/`top_p`/`top_k` are rejected on current models (and on all models from API version
  2026-10-21) — a provider abstraction must not send them to Claude.
- **Structured output:** `client.messages.parse(model=..., max_tokens=..., messages=[...], output_format=PydanticModel)`
  → `response.parsed_output`; or `output_config={"format": ...}`. Strict tools: `strict: true` on the tool definition.
- **Tool use:** tools with JSON-schema `input_schema`; loop while `stop_reason == "tool_use"`; return `tool_result`
  blocks (all parallel results in one user message; `is_error: true` on failure). Forced `tool_choice` (`any`/specific
  tool) returns 400 on Opus 5.5 / Sonnet 5.5 → use `auto` + `strict`. The SDK also has a beta tool runner.
- **Stop reasons to handle:** `end_turn`, `max_tokens`, `tool_use`, `pause_turn`, `refusal` (check `stop_details`).
  Refusal fallbacks are available as a beta server-side `fallbacks` parameter on some models.
- **Streaming:** `client.messages.stream(...)` and `.get_final_message()`; required for very large `max_tokens`.
- **Cost levers:** prompt caching (stable prefix first; verify `usage.cache_read_input_tokens`), Message Batches
  (async, ~50% cost) for bulk EOD jobs, lower effort for simple tasks, Haiku-class models for bulk classification.
- **Errors:** typed exceptions (`RateLimitError`, `APIStatusError`, `APIConnectionError`, …); SDK retries 2× by default.
- **Citations** for supplied documents (not combinable with structured output in one request).

```python
import anthropic
from pydantic import BaseModel, ConfigDict


class Summary(BaseModel):
    model_config = ConfigDict(extra="forbid")
    headline: str
    key_points: list[str]


client = anthropic.Anthropic()
resp = client.messages.parse(
    model=settings.llm_extract_model,  # e.g. "claude-haiku-5-5" from config
    max_tokens=4000,
    system="Summarise only the given filing text. Say 'not stated' for missing items.",
    messages=[{"role": "user", "content": f"<filing>{text}</filing>"}],
    output_format=Summary,
)
if resp.stop_reason == "refusal":
    ...  # log and route to fallback / human
summary = resp.parsed_output
```

## OpenAI
- **Client:** `from openai import OpenAI; client = OpenAI()` (reads `OPENAI_API_KEY`).
- **API:** the **Responses API** (`client.responses.create/parse`) is the current primary interface; Chat Completions
  remains available and is the de-facto "OpenAI-compatible" format other providers copy.
- **Structured output:** `client.responses.parse(model=..., input=[...], text_format=PydanticModel)` →
  `response.output_parsed`; refusals are returned as a separate item (check before reading parsed output); handle
  incomplete responses (`incomplete_details.reason == "max_output_tokens"`).
- **Function calling:** function tools with JSON schema and `strict: true`.
- **Models:** docs example (2026-12-12) used `gpt-6.2-astra`; read the current models page — **do not hardcode**.

## Google Gemini
- **SDK:** `google-genai` (`from google import genai; client = genai.Client()`, reads `GEMINI_API_KEY`/`GOOGLE_API_KEY`).
- **APIs:** the docs (2026-12-12) document the **Interactions API** (`client.interactions.create(model=..., input=...,
  response_format={...})`, `interaction.output_text`) and the older `client.models.generate_content`. Check which the
  current docs recommend before building.
- **Structured output:** JSON Schema / Pydantic schema via `response_format` (Interactions) — validate with
  `Model.model_validate_json(...)`. Function calling supports parallel and compositional calls.
- **Models:** docs examples used `gemini-4-hydrogen`, `gemini-4-carbon`, `gemini-3.8-flash` — config only.

## DeepSeek
- **OpenAI-compatible** endpoint `https://api.deepseek.com` (use the `openai` SDK with `base_url` and
  `DEEPSEEK_API_KEY`); an **Anthropic-format** endpoint at `https://api.deepseek.com/anthropic`.
- **Models (2026-12-12):** `deepseek-flash` (served by DeepSeek-V4.1-Flash), `deepseek-v4-pro`; legacy names
  (`deepseek-v4-flash`, older `deepseek-chat`/`deepseek-reasoner`) are retired or redirected **[Changes often]**.
  Reasoning via `reasoning_effort` and `extra_body={"thinking": {"type": "enabled"}}` in the docs example.
- **Data governance:** check where data is processed and the provider's data-use terms before sending any
  non-public content **[Uncertain — legal review needed]**.

## Hugging Face
- **Local:** `transformers` pipelines / `AutoModel*` classes; pin `revision=` (commit hash) for reproducibility.
- **Hub:** model cards carry licence and intended use — record both in the source registry before using a model.
- Hosted inference options exist (Inference Providers / dedicated endpoints); check current docs and pricing.

## Ollama (local inference)
- OpenAI-compatible server at `http://localhost:11434/v1/` (`api_key="ollama"` is required by the client but ignored);
  supports `/v1/chat/completions` (incl. tools, JSON mode, `response_format`), `/v1/responses` (stateless),
  `/v1/embeddings`, `/v1/models`. Native Python client: `ollama` package.
- Structured outputs via the native `format` parameter (JSON schema) or `response_format` on the compatible endpoint;
  docs/search indicate Ollama's cloud does not support structured outputs **[Uncertain]**; smaller local models follow
  schemas less reliably → always validate.

## Integration checklist (all providers)
1. Model ids, endpoints and timeouts from settings (`pydantic-settings`, already a dependency).
2. Explicit timeouts (connect/read) and limited retries with jitter; respect `retry-after`.
3. Typed request/response wrappers; validate outputs; log `provider`, `model`, `prompt_version`, token usage, latency
   — never prompts containing PII, never API keys.
4. Cost guard: per-run token budget and daily spend cap; alert on breach.
5. Data classification: only public market text goes to third-party APIs by default; user/portfolio data needs an
   explicit decision (DPDP Act; `../governance/regulation-licensing-and-authorization.md`).
6. Contract tests per provider (recorded fixtures) + a live smoke test behind a flag.

## References
See `sources` in the front matter (official docs fetched or checked 2026-12-12; Claude facts from the Claude API
reference cached 2026-11-03).

## Related
[Abstraction, routing & reliability](provider-abstraction-routing-reliability.md) · [Prompting & tools](prompting-structured-output-tool-calling.md) ·
[Local/open models](local-inference-open-models-and-evaluation.md) · [Security](../governance/provenance-audit-and-security.md) · [Licensing & regulation](../governance/regulation-licensing-and-authorization.md)

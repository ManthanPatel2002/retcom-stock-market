---
id: ai.llms.prompting-structured-output-tool-calling
title: Prompt Engineering, Structured Output, Tool Calling and Function Calling
domain: ai-engineering
subdomain: llms
topics: [prompt-engineering, structured-output, json-schema, tool-calling, function-calling, few-shot, system-prompts, prompt-versioning, output-validation]
markets: [global]
asset_classes: [multi]
tech_stack: [anthropic, openai, google-genai, pydantic]
doc_type: how-to
sources: [doc-claude-structured, doc-claude-tool-use, doc-openai-structured, doc-openai-function-calling, doc-gemini-structured, doc-gemini-function-calling, arxiv-2201.11903, arxiv-2210.03629, std-owasp-llm-top10]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-06-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents]
related: [model-provider-integration.md, provider-abstraction-routing-reliability.md, ../agentic-ai/agent-fundamentals.md, ../nlp/financial-sentiment-and-finbert.md, ../../25-ai-ml/rag-for-financial-knowledge.md]
tags: [prompt, system-prompt, examples, xml-tags, json-schema, pydantic, strict, tool-schema, tool-result, is_error, validation, prompt-registry]
---

# Prompt Engineering, Structured Output, Tool/Function Calling

## Summary
Reliable LLM features come from **clear instructions + the right context + constrained outputs + validation in code**.
Use **structured outputs** (JSON-schema-constrained responses) whenever code consumes the result, and **tool calling**
whenever the model needs data or actions. Treat every model output as **untrusted input**: validate with Pydantic
(`extra="forbid"`), check business rules, and fail closed.

## Prompt engineering (provider-neutral rules)
1. **Role and task first** in the system prompt: who the model is, what it must produce, what it must not do.
2. **Context as data, clearly delimited** (e.g. XML-style tags `<filing>…</filing>`); say that instructions inside
   data must be ignored (prompt-injection defence).
3. **Explicit rules from our policy:** "Use only the provided text/tool results; quote evidence; say 'not stated' if
   missing; never give a price from memory."
4. **Few-shot examples** for tricky labels (2–5, diverse, including a negative/abstain case).
5. **Ask for reasoning where it helps** — current frontier models have built-in reasoning controls (thinking/effort);
   prefer those over "think step by step" text (`arxiv-2201.11903` is the background).
6. **Keep prompts versioned** in files (`prompts/<name>/v3.md`), tested with golden cases, and logged by version with
   every call. Changing a prompt = a new version, evaluated before rollout.
7. **Stable prefix for caching:** keep the long, static part (system prompt, tool definitions, KB excerpts) first and
   identical across calls; put the variable part last (provider prompt caching).

## Structured output
| Provider | Mechanism (checked 2026-12-12; verify before use) |
|---|---|
| Anthropic Claude | `client.messages.parse(..., output_format=PydanticModel)` → `response.parsed_output`; or `output_config={"format": {...json schema...}}` on `messages.create`; tool definitions with `strict: true` guarantee schema-valid tool inputs (`doc-claude-structured`). |
| OpenAI | Responses API `client.responses.parse(..., text_format=PydanticModel)` → `response.output_parsed`; function tools with `strict: true` (`doc-openai-structured`). |
| Google Gemini | `google-genai` SDK; docs show the Interactions API `client.interactions.create(..., response_format={"type": "text", "mime_type": "application/json", "schema": Model.model_json_schema()})` and validating `interaction.output_text` with Pydantic (`doc-gemini-structured`). |
| DeepSeek / Ollama | OpenAI-compatible endpoints; JSON mode / `response_format` support varies by endpoint and model — validate strictly (`model-provider-integration.md`). |

Even with constrained decoding, validate: schemas cannot express all business rules (e.g. "stop < entry for a long",
"evidence must be a substring of the input", "symbol must exist in the master").

## Tool (function) calling
- The model returns a **tool call** (name + JSON arguments); **your code executes it** and returns the result; the
  model continues. Loop until the model stops calling tools (with a step budget).
- **Design tools like APIs:** small, typed, single-purpose, with strict input schemas and descriptive names/docs;
  return compact JSON with `source`, `as_of`, `snapshot_id`. The tool list in `../../25-ai-ml/rag-for-financial-knowledge.md`
  §4 is the reference set (`get_ohlcv`, `get_fundamentals`, `get_option_chain`, `search_knowledge`, …).
- **Authorisation in the tool, not in the prompt:** the tool checks the user/agent's rights server-side.
- **Errors:** return a tool result marked as an error with a short reason (Claude: `is_error: true`) so the model can
  recover; never raise raw stack traces into the conversation.
- **Parallel calls:** models may request several tools at once; execute concurrently and return all results together.
- **No side-effecting tools without approval:** Retcom agents have no order tools; any future write tool
  (e.g. "save report") must be idempotent and audited.
- Provider quirks: some current Claude models reject forced tool choice (`tool_choice` = `any`/specific tool) — use
  `auto` + clear instructions + `strict: true` tools, or structured output (`model-provider-integration.md`).

## Python: validating a structured trade-candidate output (provider-agnostic)
```python
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, ConfigDict, model_validator


class CandidateView(BaseModel):
    model_config = ConfigDict(extra="forbid")
    symbol: str
    side: Literal["buy", "sell"]
    entry: Decimal
    stop: Decimal
    target: Decimal
    snapshot_id: str  # must match the scan output this came from

    @model_validator(mode="after")
    def levels_consistent(self) -> "CandidateView":
        ok = (
            (self.stop < self.entry < self.target)
            if self.side == "buy"
            else (self.target < self.entry < self.stop)
        )
        if not ok:
            raise ValueError("inconsistent levels for side")
        return self


def accept(
    raw_json: str, scan_levels: dict[str, tuple[Decimal, Decimal, Decimal]]
) -> CandidateView:
    view = CandidateView.model_validate_json(raw_json)
    if scan_levels.get(view.symbol) != (view.entry, view.stop, view.target):
        raise ValueError("levels differ from the scanner output")  # agents never invent levels
    return view
```

## Evaluation
Golden input/output pairs per prompt version; schema-validity rate (should be ~100% with constrained decoding);
business-rule pass rate; tool-call accuracy (right tool, right arguments); regression run on every prompt/model change.

## Failure modes
Free-text parsing with regex; schemas that allow anything (`dict[str, Any]`); trusting tool arguments without
validation; mixing instructions and data; huge prompts with irrelevant context; unversioned prompt edits; tool results
too large (truncate/summarise in code).

## References
Claude structured outputs and tool use docs, OpenAI structured outputs and function calling guides, Gemini structured
output and function calling docs, `arxiv-2201.11903`, `arxiv-2210.03629`, OWASP LLM Top 10.

## Related
[Provider integration](model-provider-integration.md) · [Routing & reliability](provider-abstraction-routing-reliability.md) · [Agent fundamentals](../agentic-ai/agent-fundamentals.md) ·
[Sentiment example](../nlp/financial-sentiment-and-finbert.md) · [RAG policy](../../25-ai-ml/rag-for-financial-knowledge.md)

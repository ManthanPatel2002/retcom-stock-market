---
id: ai.agentic-ai.durable-execution-hitl-evaluation-security
title: Durable Execution, Checkpointing, Retries, Human-in-the-loop, Agent Observability, Agent Evaluation and Agent Security
domain: ai-engineering
subdomain: agentic-ai
topics: [durable-execution, checkpointing, retries, human-in-the-loop, human-approval, agent-observability, agent-evaluation, agent-security, prompt-injection, least-privilege]
markets: [global, IN]
asset_classes: [multi]
tech_stack: [langgraph, postgresql, redis, claude-code, opentelemetry]
doc_type: how-to
sources: [doc-langgraph-interrupts, doc-langgraph-persistence, std-owasp-llm-top10, std-nist-ai-rmf, doc-otel-genai, blog-anthropic-effective-agents]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-06-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents, financial-advisor]
related: [agent-fundamentals.md, orchestration-patterns.md, ../frameworks/langgraph.md, ../governance/provenance-audit-and-security.md, ../governance/regulation-licensing-and-authorization.md, ../llms/local-inference-open-models-and-evaluation.md]
tags: [checkpoint, resume, idempotency, outbox, interrupt, approval-gate, trace, span, run-replay, task-success, tool-accuracy, injection, excessive-agency, sandbox, hooks]
---

# Durable Execution, HITL, Agent Observability, Evaluation and Security

## Summary
Agent runs fail mid-way (timeouts, rate limits, crashes). **Durable execution** persists state after each step so a
run resumes instead of restarting. **Human-in-the-loop (HITL)** pauses at decision points for approval. **Observability**
records every step so failures and costs can be explained. **Evaluation** measures task success. **Security** limits
what an agent can do even if its inputs are malicious. Retcom already applies several of these (run records keyed by
`run_id`, hooks that block forbidden actions, user-only approvals); this doc defines the full checklist.

## Durable execution and checkpointing
- **Checkpoint after every step:** step name, inputs (ids, not blobs), outputs, status, attempt count, timestamps.
- **Resume semantics:** completed steps are skipped; the failed step reruns with the same inputs → steps must be
  **idempotent** (upserts keyed by `run_id + step + agent`), external side effects guarded by an idempotency key.
- **Retries:** per-step policy (attempts, backoff, which errors are retryable); poison steps go to a dead-letter state
  with a clear error, visible in the UI/report.
- **Timeouts** per step and per run; the run report lists incomplete steps (Retcom reports must show "missing data").
- Frameworks: LangGraph checkpointers persist graph state per `thread_id` (InMemorySaver for tests; `PostgresSaver`
  from `langgraph-checkpoint-postgres` for production) (`doc-langgraph-persistence`). A Postgres table + a small
  step runner gives the same guarantees without a framework.

## Human-in-the-loop and human approval
| Decision | Who approves | Mechanism |
|---|---|---|
| Publishing a paper recommendation | Code gates (risk, consensus); user sees report | Automatic for paper only |
| Strategy promotion/rollback, reweighting, strategy changes | **User only** | `advisor change propose` → user decision; guard blocks agents |
| Knowledge-base changes | User (review of diffs) | Git |
| Any real-money action | **User places it personally** — Retcom never places orders | Not implemented by design |
- LangGraph `interrupt()` pauses a node and resumes with `Command(resume=value)` on the same `thread_id`; the node
  re-runs from its start on resume, so side effects must come after the interrupt or be idempotent
  (`doc-langgraph-interrupts`).
- Approval requests must show: what will change, evidence, risk numbers, and how to roll back.
- Record approver, time, and the exact version approved (audit trail).

## Agent observability
- **Trace per run:** run → steps → agent invocations → model calls → tool calls, with ids, timings, tokens, cost,
  inputs/outputs (redacted), validation results, and errors. OpenTelemetry GenAI conventions (`doc-otel-genai`) or the
  existing advisor DB tables + JSON logs (`news/logjson.py` style).
- **Dashboards/alerts:** run success rate, step failure counts, p95 step latency, cost per run, number of vetoes,
  missing-data frequency, agent "no view" rate.
- **Replay:** given a `run_id`, reproduce inputs (snapshots) to re-run a step with a new prompt/model for comparison.

## Agent evaluation
| Level | Metric | How |
|---|---|---|
| Output validity | Schema pass rate; levels match scanner | Deterministic checks (already in `store.submit`) |
| Evidence | % claims with valid `snapshot_id`/`knowledge_used`; no invented numbers | Deterministic |
| Tool use | Right tool, valid args, no forbidden calls | Trace analysis |
| Task success | Report complete, correct run steps executed | Checklist per run type |
| Decision quality | Paper outcomes per agent after costs; calibration of strength vs results | Performance reviewer (needs n ≥ 30) |
| Efficiency | Tokens, cost, wall time per run | Traces |
| Robustness | Behaviour on stale data, missing data, conflicting views, injected text | Scenario tests (fixtures) |
Build **scenario fixtures** (frozen snapshots of a premarket/eod run with known correct outcomes) and run them on every
prompt/skill/model change — the agent equivalent of unit tests.

## Agent security (OWASP LLM Top 10, `std-owasp-llm-top10`; NIST AI RMF, `std-nist-ai-rmf`)
1. **Prompt injection (direct and indirect):** news/filings/web text is data; agents cannot execute instructions found
   in it; tool results are wrapped and labelled; hooks enforce command allow-lists (Retcom: only `bin/advisor` and
   `bin/news`, single-quoted JSON, no pipes/heredocs).
2. **Excessive agency:** least-privilege tools per agent; no order placement tools; no file edits by advisor agents;
   approvals reserved for the user.
3. **Insecure output handling:** validate outputs before use; never render model output as HTML unescaped; never pass
   it to a shell or SQL unparameterised.
4. **Sensitive data:** no PII/tokens in prompts or traces; per-user data only via authorised tools.
5. **Supply chain:** pin model versions, SDKs, MCP servers/tools; review third-party tools before enabling.
6. **Denial of wallet:** token budgets, rate limits, loop limits.
7. **Model theft/abuse:** API keys scoped per environment, rotated, spend-limited.

## Failure modes
Non-idempotent steps duplicated on retry; approvals without context; traces containing secrets; evaluation only on
happy paths; agents granted broad shell access; trusting "the agent said it checked".

## References
LangGraph interrupts and persistence docs, `std-owasp-llm-top10`, `std-nist-ai-rmf`, `doc-otel-genai`, `blog-anthropic-effective-agents`.

## Related
[Agent fundamentals](agent-fundamentals.md) · [Orchestration](orchestration-patterns.md) · [LangGraph](../frameworks/langgraph.md) ·
[Provenance & security](../governance/provenance-audit-and-security.md) · [Regulation & authorization](../governance/regulation-licensing-and-authorization.md) · [LLM evaluation](../llms/local-inference-open-models-and-evaluation.md)

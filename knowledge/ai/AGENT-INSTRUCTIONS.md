---
id: ai.meta.agent-instructions
title: Instructions for AI Coding Agents Working on Retcom AI/ML Features
domain: meta
subdomain: instructions
topics: [coding-agents, workflow, leakage, baselines, model-selection, safety, paper-trading]
markets: [IN, US, global]
asset_classes: [multi]
tech_stack: [python, claude-code]
doc_type: instructions
sources: [book-afml, paper-dsr-2014, paper-pbo-2017, paper-harvey-liu-zhu-2016, arxiv-2205.13504, std-nist-ai-rmf]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-06-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents]
related: [README.md, architecture/system-architecture.md, architecture/agent-integration.md, machine-learning/validation-and-leakage.md, governance/regulation-licensing-and-authorization.md, ../17-quant/robustness-testing.md]
tags: [rules, checklist, claude-code, codex, do-not, must]
---

# Instructions for AI Coding Agents (Claude Code and others)

These rules apply to every coding agent that designs, implements, tests or changes AI/ML, quant, RAG or agent
features in the Retcom repos. They **add to** the workspace `CLAUDE.md` (security, Decimal money, UTC datetimes,
knowledge-first workflow) and never relax it. If a rule here conflicts with a direct instruction from the user, stop
and ask.

## 1. Before you write code
1. **Inspect the existing codebase first.** Read the repo `CLAUDE.md`, `NOTES.md`, `docs/DECISIONS.md` and the module
   you touch. Retcom already has: a strategy engine and walk-forward backtester (`retcom_market.backtest`,
   `retcom_market.strategies`), an Indian cost model (`advisor/costs.py`, `sim/charges.py`), promotion gates (`backtest/gates.py`, `agents/gates.py`), a risk engine
   (`advisor/risk.py`), a consensus engine (`agents/consensus.py`), a regime classifier (`advisor/regime.py`),
   confidence scoring (`advisor/confidence.py`), promotion gates (`advisor/defaults/gates.toml`), paper trading
   (`sim/`), the news pipeline (`news/`) and the history store (`hist/`). Reuse them. Do not build a parallel one.
2. **Retrieve knowledge before architectural decisions.** Start at `knowledge/README.md` and `knowledge/ai/README.md`,
   read only the sections you need, and say which files you used. **[Fact]** is binding; **[Strategy]/[Opinion]** are
   choices; **[Uncertain]/[Changes often]** must be checked before you hardcode them.
3. **Use current official documentation** for any library or model API. Versions in `ai/sources/source-registry.json`
   were checked on 2026-12-12; they go stale. Check the installed version (`pip show`, `requirements.lock`) and the
   official docs before you write API calls. Never invent a function, parameter or model id.
4. **Identify missing data before proposing a predictive model.** List: which inputs exist, from which date, at what
   frequency, whether they are point-in-time (fundamentals restated? index membership survivorship-free? news archive
   start date?). Known gaps are in `docs/agents/ARCHITECTURE.md` §7 (no historical news archive before 2026-12, no
   point-in-time index membership, expired F&O history gaps, charges only dated from 2020-07). A model that needs data
   we do not have is a **data task first**.

## 2. Modelling rules
5. **Avoid look-ahead bias and leakage.** Features at time t use only data published before the decision time
   (`as_of`), not the bar timestamp. Fundamentals use the **filing date**, not the period end. Labels that span N bars
   need purging + embargo in cross-validation. Fit scalers, PCA, feature selection and hyper-parameters **inside**
   each training fold. Details: `machine-learning/validation-and-leakage.md`.
6. **Simple baselines first.** Every model must beat, out of sample and after costs: (a) a naive baseline (zero
   return, last value, historical mean, buy-and-hold, persistence of volatility), (b) a simple linear/logistic or rule
   baseline, before anything with more than ~1,000 parameters is tried. Deep models on daily Indian equity data rarely
   beat strong tabular baselines **[Opinion — test it]**; even for long-horizon forecasting a linear model was
   competitive with transformers (`arxiv-2205.13504`).
7. **Explain model-selection decisions** in the PR / NOTES: problem type, data size, why this model, what alternatives
   were rejected and why, expected failure modes. Use the decision tables in `README.md` §3.
8. **Count your trials.** Every backtest, hyper-parameter setting and feature set you try is a trial. Record the
   number; report the deflated Sharpe ratio or PBO when you claim an edge (`paper-dsr-2014`, `paper-pbo-2017`).
   Multiple testing makes "significant" results common by chance (`paper-harvey-liu-zhu-2016`).
9. **Evaluate in money, after costs.** Use the existing cost model (STT, exchange fees, stamp duty, GST, SEBI fee,
   brokerage, slippage). Money values are `Decimal` at the boundary (repo rule); vectorised research maths may use
   float64 arrays for returns, but P&L, charges and position values written to the DB or shown to users are `Decimal`.
10. **Validate against baselines with a test of significance** (e.g. Diebold–Mariano for forecasts, bootstrap CI for
    expectancy) and across regimes. One good period is not evidence.

## 3. Engineering rules
11. **Modular, testable Python.** Pure functions for features/labels; side effects (I/O, DB, HTTP, LLM calls) at the
    edges behind small interfaces so tests can use fakes. Full type hints, `mypy` clean, `ruff` clean.
12. **Generate tests and evaluation procedures with the feature.** Unit tests for every calculation (edge cases:
    empty series, NaN, zero volume, single row, holidays, corporate-action day). A leakage test for every feature
    pipeline (shift the future and assert features do not change). A golden-file test for prompt/structured-output
    parsing. An eval script for any model, stored with its results.
13. **Validate every external input** (market data, broker API, LLM output, scraped text) with a strict schema
    (Pydantic, `extra="forbid"`). LLM output is untrusted input.
14. **Reproducibility:** fix seeds, log data snapshot ids, code version (git sha), config and library versions with
    every experiment (see `mlops/data-pipelines-tracking-and-registry.md`).
15. **No new dependency without need.** Prefer what is already in `pyproject.toml` (numpy, polars, pyarrow, httpx,
    pydantic, sqlalchemy, redis). Before adding one: check maintenance, licence (GPL/Commons-Clause risk, see
    `libraries/python-library-guide.md`), pin it, run `pip-audit`.

## 4. Claims and safety
16. **Never claim a model or strategy is profitable without evidence**: out-of-sample, after costs, with the number
    of trials, with confidence intervals, through the promotion gates (Gates 1–6 in `gates.toml`). Say "the backtest
    shows X under assumptions Y", never "this makes money".
17. **Separate paper trading from live trading.** Paper code paths (`sim/`, auto-paper) must not import or call order
    placement. Live order placement does not exist in Retcom today; do not add it.
18. **Enforce risk limits in code** (risk engine veto, per-trade/day/heat/drawdown limits). A model output never
    bypasses `advisor/risk.py`.
19. **Never enable real-money trading** — no order APIs, no broker order endpoints, no "auto-execute" flag — without
    the user's explicit, written authorization in the conversation **for that specific change**, plus a compliance
    check (SEBI retail algo framework, `../24-algo-trading/sebi-retail-algo-framework.md`). A Bash hook already blocks
    order-related words; do not work around it.
20. **Experimental by default.** Anything new (deep forecasting, RL, LLM-generated signals) is `status: experimental`
    and may only feed paper books and "shadow" logs until it passes the gates and the user approves.
21. **No secrets or PII** in code, prompts, logs, eval sets or the knowledge base. LLM prompts must not contain
    account numbers, PAN, phone numbers or broker tokens.

## 5. Definition of done (report each line)
- Knowledge files used (or "no relevant knowledge found").
- Data availability and point-in-time status stated; leakage test present.
- Baselines run; results out of sample, after costs; trial count reported.
- Inputs validated · authz enforced · no raw SQL · no secrets/PII in code or logs.
- Errors safe · new deps audited · types, lint and tests pass.
- Paper/live separation untouched; no order placement added.
- `NOTES.md` updated (done / next); new facts proposed for the knowledge base, not invented.

---
name: strategy-lifecycle
description: Improve a strategy only through the logged loop: hypothesis, exact rules, new version, backtest, paper, user approval, rollback.
user-invocable: false
---

# strategy-lifecycle

Group: global · Version: 1

## Knowledge (read only the needed sections; cite file#section in `knowledge_used`)
- `stock-market/knowledge/17-quant/strategy-evaluation-metrics.md`
- `stock-market/knowledge/17-quant/robustness-testing.md`
- `stock-market/knowledge/24-algo-trading/execution-and-backtest-infrastructure.md`

## Procedure
Status: `candidate` → `backtested` → `paper` → `approved` → `retired` (+ `suspended` by the drift monitor, which rolls back to the last approved version).
1. Hypothesis: one sentence, testable, with the evidence that suggested it (N closed trades, metric, losing pattern).
2. Exact change: parameter values inside the template's ranges, or "new template" (needs a coding session; you only describe it).
3. Propose: `stock-market/bin/advisor strategy propose --id <strategy_id> --param name=value [--param ...] --note "<hypothesis; evidence: N trades, metric>"`. This adds a NEW `candidate` version (logged in `advisor.changes`); the running version is untouched. At most 3 per agent per week.
4. Evidence: `stock-market/bin/advisor strategy backtest --id <strategy_id> --version <v> --walk-forward`. Passing Gates 2–5 moves it to `backtested` (engine). The user decides `backtested → paper` (your own paper book); the daily review scores Gate 6; only the user approves (`paper → approved`).
5. Never edit a running version. Never re-propose a failed change without new evidence. Every step is logged in `advisor.changes` and `CHANGELOG-advisor.md`.

Data rule: every number comes from a CLI output with a `snapshot_id`. If data is missing or stale, say so and lower confidence or skip.

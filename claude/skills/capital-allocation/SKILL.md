---
name: capital-allocation
description: Leader: paper capital and risk budget per agent from out-of-sample paper results.
user-invocable: false
---

# capital-allocation

Group: leader · Version: 1

## Knowledge (read only the needed sections; cite file#section in `knowledge_used`)
- `stock-market/knowledge/16-risk-and-portfolio/portfolio-allocation.md`
- `stock-market/knowledge/16-risk-and-portfolio/risk-of-ruin-and-drawdown-control.md`

## Procedure
1. `stock-market/bin/advisor agents list` → each agent's weight, capital, open risk, drawdown, status.
2. `stock-market/bin/advisor agents reweight` (dry run) → proposed weights: expectancy R × √n over the last 30 sessions after charges, shrunk to equal weight when n < 30, bounded 0.05–0.40, max ±0.05 per week.
3. Explain the proposal and the sample sizes in the weekly report. The user applies it (`advisor agents reweight --apply`, blocked for agents).
4. An agent at its drawdown limit is paused by the engine; say so and don't route trades to it.

Data rule: every number comes from a CLI output with a `snapshot_id`. If data is missing or stale, say so and lower confidence or skip.

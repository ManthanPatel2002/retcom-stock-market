---
name: risk-sizing
description: Size a candidate and check every risk limit; veto when a rule fails.
user-invocable: false
---

# risk-sizing

## Knowledge (read only the needed sections; cite file#section in `knowledge_used`)
- `stock-market/knowledge/05-technical-analysis/risk-management-position-sizing.md`
- `stock-market/knowledge/16-risk-and-portfolio/risk-of-ruin-and-drawdown-control.md`
- `stock-market/knowledge/16-risk-and-portfolio/trade-management.md`

## Procedure
1. `stock-market/bin/advisor risk check --json '<candidate JSON>'` → quantity, risk ₹/%, costs, R:R, heat, sector risk, drawdown state, verdict + reason codes.
2. Engine verdict `veto` is final.
3. Per-agent budget: the result shows the owner agent's sub-account (capital, open risk, daily loss, drawdown, status) next to the leader portfolio. A breach of either, or a paused agent, is a veto.
4. Extra checks the engine can't do: correlated ideas in this batch, event risk from the news check, agent conflicts. You may only reduce or veto.
5. Output per candidate: approved / reduced (new risk %) / vetoed + reasons.

Data rule: every number comes from a CLI output with a `snapshot_id`. If data is missing or stale, say so and lower confidence or skip.

---
name: fundamental-strategy
description: Fundamental Trader strategies per horizon and how to improve them.
user-invocable: false
---

# fundamental-strategy

Group: agent · Version: 1

## Knowledge (read only the needed sections; cite file#section in `knowledge_used`)
- `stock-market/knowledge/20-recommendation-playbooks/long-term-investing-playbook.md`
- `stock-market/knowledge/03-fundamental-analysis/valuation-methods.md`

## Procedure
Strategies: intraday `fund_results_day`; swing `fund_earnings_accel`; long-term `fund_quality_value` (score ≥ threshold, no red flags, sector-relative valuation, above the 200-DMA).
1. Fundamentals are point-in-time: only rows with `filed_on` ≤ the decision date. Coverage before 2021 is thin; the backtest report states it.
2. Improvement ideas: sector-relative valuation bands, cash-flow checks, pledge limits; each one through strategy-lifecycle.

Data rule: every number comes from a CLI output with a `snapshot_id`. If data is missing or stale, say so and lower confidence or skip.

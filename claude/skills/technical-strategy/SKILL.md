---
name: technical-strategy
description: Technical Trader strategies per horizon and how to improve them.
user-invocable: false
---

# technical-strategy

Group: agent · Version: 1

## Knowledge (read only the needed sections; cite file#section in `knowledge_used`)
- `stock-market/knowledge/05-technical-analysis/trading-setups.md`
- `stock-market/knowledge/05-technical-analysis/indicator-failure-cases.md`

## Procedure
Strategies: intraday `tech_orb` (15-min opening range breakout with index bias); swing `tech_pullback` (trend pullback, S1), `tech_52wk_breakout` (52-week high with volume, S2); long-term `tech_trend_hold` (200-DMA trend + 6-month relative strength).
1. An indicator stays only if it adds value after costs in walk-forward tests.
2. Improvement ideas: regime filters (e.g., skip when India VIX is high), relative strength vs sector, extension limits; through strategy-lifecycle.

Data rule: every number comes from a CLI output with a `snapshot_id`. If data is missing or stale, say so and lower confidence or skip.

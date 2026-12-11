---
name: regime-check
description: Classify the market regime (trend, volatility, breadth, macro) and list allowed styles.
user-invocable: false
---

# regime-check

## Knowledge (read only the needed sections; cite file#section in `knowledge_used`)
- `stock-market/knowledge/20-recommendation-playbooks/recommendation-framework.md`
- `stock-market/knowledge/05-technical-analysis/breadth-and-relative-strength.md`
- `stock-market/knowledge/13-economics-macro/monetary-policy-and-rates.md`

## Procedure
1. `stock-market/bin/advisor regime` → trend, vol (India VIX percentile), breadth (% above 200-DMA), macro, allowed-styles table.
2. Missing breadth or VIX → state `unknown` for that part and allow only the styles that are ✅ in every possible state.
3. Quote the regime in every report.

Data rule: every number comes from a CLI output with a `snapshot_id`. If data is missing or stale, say so and lower confidence or skip.

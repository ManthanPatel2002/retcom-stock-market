---
name: commodity-fx-check
description: Read crude, metals, gold, USD/INR, DXY and yields and map them to Indian sector winners and losers.
user-invocable: false
---

# commodity-fx-check

## Knowledge (read only the needed sections; cite file#section in `knowledge_used`)
- `stock-market/knowledge/11-commodities/commodity-market-linkages.md`
- `stock-market/knowledge/13-economics-macro/macro-sector-impact-matrix.md`
- `stock-market/knowledge/13-economics-macro/monetary-policy-and-rates.md`

## Procedure
1. `stock-market/bin/advisor data macro`.
2. For each mover above its 1-ATR daily move, use the linkage tables to find the sectors hit and helped.
3. Rates: US 10Y and India 10Y direction → banks, NBFCs, rate-sensitives. Rupee → IT, pharma, importers.
4. Output sector views (`SECTOR:<name>`) with strength and evidence.

Data rule: every number comes from a CLI output with a `snapshot_id`. If data is missing or stale, say so and lower confidence or skip.

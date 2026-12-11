---
name: flow-analysis
description: Analyse FII/DII cash, participant-wise OI, bulk/block deals and insider/promoter disclosures.
user-invocable: false
---

# flow-analysis

## Knowledge (read only the needed sections; cite file#section in `knowledge_used`)
- `stock-market/knowledge/14-derivatives/oi-and-option-chain-analysis.md`
- `stock-market/knowledge/18-market-microstructure/block-bulk-and-special-windows.md`
- `stock-market/knowledge/10-global-markets/global-factors-india.md`

## Procedure
1. `stock-market/bin/advisor data flows --days 20`. If `stale: true` (manual import not done), report `missing_data: flows` and give no view.
2. Cash: 5-day and 20-day FII and DII net totals. Note whether the figures are provisional or final.
3. Participant OI: FII index-futures long % and its change. Extremes (< 20% or > 70%) are contrarian watch, not a signal by themselves ([Opinion]).
4. Deals and insider: promoter or insider buying in candidates → mild bull evidence. Pledge increase → red flag.

Data rule: every number comes from a CLI output with a `snapshot_id`. If data is missing or stale, say so and lower confidence or skip.

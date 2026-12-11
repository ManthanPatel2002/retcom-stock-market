---
name: data-access
description: Which advisor CLI gives which data, how fresh it must be, and what to do when it is missing.
user-invocable: false
---

# data-access

Group: global · Version: 1

## Knowledge (read only the needed sections; cite file#section in `knowledge_used`)
- `stock-market/knowledge/20-recommendation-playbooks/data-inputs-catalogue.md`
- `stock-market/knowledge/19-events/corporate-action-adjustments.md`
- `stock-market/knowledge/02-official-sources/trading-hours-and-sessions.md`

## Procedure
1. Catalogue (all print JSON with `snapshot_id`, `as_of`):
   - context: `advisor context show --run <id>` (regime, event mode, support-agent notes)
   - prices/levels: `advisor agents scan --agent <id> --horizon <h> --run <id>` (never compute levels yourself)
   - regime: `advisor regime --run <id>` · news: `advisor news-check --scope <style> --symbols ...`
   - fundamentals: `advisor fundamentals --symbols ...` · options: `advisor data options --underlying ...`
   - global/macro/flows: `advisor data global|macro|flows --run <id>`
   - outcomes: `advisor perf ...`, `advisor paper status`, `advisor strategy list --agent <id>`
2. Freshness limits [Strategy]: intraday quotes ≤ 2 min, intraday news ≤ 20 min, daily bars = last session, fundamentals ≤ 2 quarters, option chain ≤ 5 min in market hours.
3. Quality checks before you trust a number: timestamp present and in the past, no gap days around holidays, prices adjusted for splits/bonus (corporate-action-adjustments), no zero volume on a "breakout" day.
4. Missing or stale → put it in `missing_data`, lower `strength` or give no view. Never fill a gap from memory.

Data rule: every number comes from a CLI output with a `snapshot_id`. If data is missing or stale, say so and lower confidence or skip.

---
name: global-cues
description: Read overnight global markets and GIFT Nifty and turn them into an India open bias and exposed sectors.
user-invocable: false
---

# global-cues

## Knowledge (read only the needed sections; cite file#section in `knowledge_used`)
- `stock-market/knowledge/10-global-markets/global-factors-india.md`
- `stock-market/knowledge/10-global-markets/us-market.md`
- `stock-market/knowledge/10-global-markets/other-asia-markets.md`

## Procedure
1. `stock-market/bin/advisor data global` → indices, futures, VIX, GIFT Nifty, with `as_of`.
2. Score risk tone: US close %, US futures %, Asia live %, VIX change. Use the transmission channels in `global-factors-india.md`.
3. Open bias: gap-up / flat / gap-down + confidence. Name the exposed sectors.
4. Anything older than the last session close is stale and gets no view.

Data rule: every number comes from a CLI output with a `snapshot_id`. If data is missing or stale, say so and lower confidence or skip.

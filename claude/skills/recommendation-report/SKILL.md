---
name: recommendation-report
description: Assemble and render the run report: market view, recommendations (full record), vetoes, missing data, open paper positions.
user-invocable: false
---

# recommendation-report

## Knowledge (read only the needed sections; cite file#section in `knowledge_used`)
- `stock-market/knowledge/20-recommendation-playbooks/recommendation-framework.md`
- `stock-market/knowledge/08-behaviour-and-compliance/sebi-ra-ia-compliance.md`

## Procedure
1. Recommendations are already published through `advisor consensus submit`. Never write a recommendation only in text.
2. `stock-market/bin/advisor report render --run <run_id>` → writes `stock-market/reports/<date>/<run>.md` from DB records.
3. Your reply: 5-line market view, the consensus table (symbol × horizon, each agent's vote, score, decision, reason), a table of recommendations (instrument, side, entry, SL, targets, timeframe, qty, risk %, R:R, confidence, owner agent), vetoed ideas with reasons, stale or missing data, and "Paper trading only, not investment advice."
4. Per-agent section: candidates kept/dropped, vetoes, the agent's paper book today (open, closed, net ₹ after charges, losers included).
5. "No recommendation today" is a valid report. Say why.

Data rule: every number comes from a CLI output with a `snapshot_id`. If data is missing or stale, say so and lower confidence or skip.

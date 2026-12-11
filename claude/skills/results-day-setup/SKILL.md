---
name: results-day-setup
description: Fundamental Trader: results-day surprise setups (intraday on the filing day, swing after).
user-invocable: false
---

# results-day-setup

Group: agent · Version: 1

## Knowledge (read only the needed sections; cite file#section in `knowledge_used`)
- `stock-market/knowledge/19-events/results-season-playbook.md`
- `stock-market/knowledge/03-fundamental-analysis/quarterly-results.md`

## Procedure
1. Surprise = latest quarter's revenue and profit growth vs the trailing 4-quarter trend (YoY and QoQ), with no red flag (cash-flow backing, one-offs, auditor notes).
2. Intraday (`fund_results_day`): only on the filing day (or D+1 09:30 when the filing time is unknown); trade the gap in the surprise direction; exit by 15:15.
3. Swing (`fund_earnings_accel`): growth acceleration confirmed over 2 quarters; enter after the filing day; hold 5–20 sessions.
4. Check the filing timestamp and the period (`as_of` quarter). One-off gains or a big tax write-back are not a surprise.

Data rule: every number comes from a CLI output with a `snapshot_id`. If data is missing or stale, say so and lower confidence or skip.

---
name: option-strategy
description: Option Trader strategies (intraday, swing) and how to improve them.
user-invocable: false
---

# option-strategy

Group: agent · Version: 1

## Knowledge (read only the needed sections; cite file#section in `knowledge_used`)
- `stock-market/knowledge/14-derivatives/option-strategy-selection-and-risk.md`
- `stock-market/knowledge/20-recommendation-playbooks/options-playbook.md`

## Procedure
Strategies: intraday `options_intraday`; swing `options_weekly` (weekly-expiry structures). No long-term.
1. Backtests use synthetic option prices where real expired-contract history is missing (labelled `synthetic`); paper trading is the real test.
2. Improvement ideas: strike distance by delta instead of points, IV-rank filters, spread width; through strategy-lifecycle.

Data rule: every number comes from a CLI output with a `snapshot_id`. If data is missing or stale, say so and lower confidence or skip.

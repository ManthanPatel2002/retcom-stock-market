---
name: trade-candidate
description: The structured candidate and view a trader agent hands to the leader (no free text, no retyped levels).
user-invocable: false
---

# trade-candidate

Group: global · Version: 1

## Knowledge (read only the needed sections; cite file#section in `knowledge_used`)
- `stock-market/knowledge/20-recommendation-playbooks/recommendation-framework.md`

## Procedure
1. Candidates come only from `advisor agents scan`. Each has `candidate_id`, strategy id + version + status, side, entry, stop, targets, valid_until, horizon, instrument, reasons, `data_coverage`.
2. Your review per candidate (AgentReport `candidates[]`): `{"candidate_id", "keep": true|false, "bias": "bull|bear|neutral", "strength": 0-1, "evidence": [..], "drop_reason": ""}`.
3. Strength guide [Strategy]: 0.8+ = several independent confirmations and fresh data; 0.6 = the strategy rules plus one confirmation; 0.4 = rules met but something weakens it; below 0.3 = drop instead.
4. A candidate is invalid (drop it) when: data older than the freshness limit, the event mode forbids new trades, it fights the regime's allowed styles, or the stop is not where the invalidation is.
5. Views without levels (`views[]`) are for conflict checks the leader asks for.

Data rule: every number comes from a CLI output with a `snapshot_id`. If data is missing or stale, say so and lower confidence or skip.

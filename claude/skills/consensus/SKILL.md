---
name: consensus
description: Leader: turn trader votes into decisions with weights, a correlation discount, thresholds and routing. Never a majority vote.
user-invocable: false
---

# consensus

Group: leader · Version: 1

## Knowledge (read only the needed sections; cite file#section in `knowledge_used`)
- `stock-market/knowledge/20-recommendation-playbooks/recommendation-framework.md`
- `stock-market/knowledge/17-quant/factor-investing-india.md`

## Procedure
1. `stock-market/bin/advisor consensus --run <run_id>` (dry) → one decision per symbol × horizon: votes (agent, signed strength), weights, correlation discount, score S, threshold, rule hit, final call, chosen candidate.
2. Rules the engine applies in order: risk veto / no-new-trades event mode → none · style not allowed in regime → drop · fundamental red flag → no swing/long-term long · news or flows view ≥ 0.6 against → drop · weighted S vs threshold (intraday 0.30, swing 0.35, long-term 0.40) · strong opposite views → no trade unless |S| ≥ threshold + 0.15 (then half size) · bearish cash swing → option bear spread or nothing · long-term with weak chart → 3 tranches.
3. Your job: read each decision, drop any with a reason the engine can't see (say it), never add or change levels.
4. `stock-market/bin/advisor consensus submit --run <run_id> [--drop <decision_id>:<reason>]` → publishes; the risk engine runs again in code.

Data rule: every number comes from a CLI output with a `snapshot_id`. If data is missing or stale, say so and lower confidence or skip.

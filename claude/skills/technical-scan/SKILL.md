---
name: technical-scan
description: Run the technical scanner for a style and review its candidates (regime fit, levels, confluence). Agents never invent levels.
user-invocable: false
---

# technical-scan

## Knowledge (read only the needed sections; cite file#section in `knowledge_used`)
- `stock-market/knowledge/20-recommendation-playbooks/recommendation-framework.md`
- `stock-market/knowledge/20-recommendation-playbooks/intraday-playbook.md`
- `stock-market/knowledge/20-recommendation-playbooks/swing-positional-playbook.md`
- `stock-market/knowledge/05-technical-analysis/stop-loss-and-targets.md`
- `stock-market/knowledge/05-technical-analysis/multi-timeframe-analysis.md`

## Procedure
1. `stock-market/bin/advisor regime` (allowed styles).
2. `stock-market/bin/advisor agents scan --agent <your id> --horizon <intraday|swing|long_term> --run <run_id>` → your strategies' candidates (`candidate_id`, strategy + version + status, entry, stop, targets, ATR, RS, volume, liquidity, data coverage).
3. For each candidate: regime fit, distance to higher-timeframe levels, extension (> 2 ATR above the 20-EMA = extended), and confluence count.
4. Keep the top 5 at most per horizon. Give keep/drop, bias, strength and evidence for each `candidate_id` (trade-candidate skill). Reasons go in plain English.

Data rule: every number comes from a CLI output with a `snapshot_id`. If data is missing or stale, say so and lower confidence or skip.

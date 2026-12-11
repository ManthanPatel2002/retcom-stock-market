---
name: confluence-setup
description: F+T Trader: fundamental shortlist plus technical timing, with thresholds fixed in advance.
user-invocable: false
---

# confluence-setup

Group: agent · Version: 1

## Knowledge (read only the needed sections; cite file#section in `knowledge_used`)
- `stock-market/knowledge/17-quant/factor-investing-india.md`
- `stock-market/knowledge/20-recommendation-playbooks/swing-positional-playbook.md`

## Procedure
Strategies: intraday `ft_quality_orb` (ORB only on quality-score names); swing `swing_ft`; long-term `longterm_ft`.
1. Shortlist: fundamental score ≥ the version's threshold and no red flags (fundamental-scorecard).
2. Timing: the strategy's technical trigger (technical-scan).
3. Regime and sector check; keep only when the evidence passes the version's thresholds. Do not add your own thresholds in a run.
4. Your vote is discounted with the Technical Trader's when both agree; lead with the fundamental evidence.

Data rule: every number comes from a CLI output with a `snapshot_id`. If data is missing or stale, say so and lower confidence or skip.

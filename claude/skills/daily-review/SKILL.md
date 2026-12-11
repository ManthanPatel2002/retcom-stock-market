---
name: daily-review
description: Review outcomes and metrics (per strategy, style, agent, confidence band) and propose evidence-based improvements.
user-invocable: false
---

# daily-review

## Knowledge (read only the needed sections; cite file#section in `knowledge_used`)
- `stock-market/knowledge/17-quant/strategy-evaluation-metrics.md`
- `stock-market/knowledge/17-quant/robustness-testing.md`
- `stock-market/knowledge/16-risk-and-portfolio/risk-of-ruin-and-drawdown-control.md`

## Procedure
1. `stock-market/bin/advisor paper status` and `stock-market/bin/advisor perf --window-days 1|5|30 --by strategy|agent|agent_style|timeframe|confidence [--agent <id>]`. A trader reviews its own book with `--agent <its id>`.
2. Report every closed recommendation, winners and losers alike: R, net ₹ after charges, reason it worked or failed (stop / target / invalidation / expiry).
3. Compare each agent's book (all risk-passed candidates) with the leader book (published only).
4. Check calibration (is the high band better than the medium band?), agent Brier scores, and auto-pause flags.
5. Proposals (weekly/monthly only, N ≥ 30): follow the strategy-lifecycle skill → `stock-market/bin/advisor strategy propose --id <id> --param k=v --note '<hypothesis + evidence>'` (new candidate version only). Daily Gate 6 / drift state: `stock-market/bin/advisor agents review` (dry run). Never apply changes.

Data rule: every number comes from a CLI output with a `snapshot_id`. If data is missing or stale, say so and lower confidence or skip.

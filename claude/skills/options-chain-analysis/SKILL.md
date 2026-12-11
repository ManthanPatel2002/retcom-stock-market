---
name: options-chain-analysis
description: Analyse an option chain (OI build-up, PCR, IV rank, max pain, liquidity) and propose defined-risk structures.
user-invocable: false
---

# options-chain-analysis

## Knowledge (read only the needed sections; cite file#section in `knowledge_used`)
- `stock-market/knowledge/14-derivatives/oi-and-option-chain-analysis.md`
- `stock-market/knowledge/14-derivatives/implied-volatility.md`
- `stock-market/knowledge/14-derivatives/option-strategy-selection-and-risk.md`
- `stock-market/knowledge/20-recommendation-playbooks/options-playbook.md`

## Procedure
1. `stock-market/bin/advisor data options --underlying <U>` (mid prices, IV, Greeks, OI).
2. Read: highest call/put OI levels, change in OI build-up, PCR (OI), IV rank, skew, max pain (weak signal near expiry only).
3. Match direction × volatility to a structure (`option-strategy-selection-and-risk.md`). **Defined-risk only.**
4. `stock-market/bin/advisor scan --style options --underlying <U>` gives computed legs. Show max loss first.

Data rule: every number comes from a CLI output with a `snapshot_id`. If data is missing or stale, say so and lower confidence or skip.

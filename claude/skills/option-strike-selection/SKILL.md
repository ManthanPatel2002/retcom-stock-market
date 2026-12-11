---
name: option-strike-selection
description: Option Trader: pick strikes and structures by premium, liquidity and max loss.
user-invocable: false
---

# option-strike-selection

Group: agent · Version: 1

## Knowledge (read only the needed sections; cite file#section in `knowledge_used`)
- `stock-market/knowledge/14-derivatives/option-greeks-in-depth.md`
- `stock-market/knowledge/14-derivatives/oi-and-option-chain-analysis.md`
- `stock-market/knowledge/02-official-sources/fo-rules.md`

## Procedure
1. Underlying: NIFTY or SENSEX for weekly expiries (the only weekly contracts [Fact]); F&O stocks and Bank Nifty use monthly expiries.
2. Liquidity [Strategy]: bid-ask spread ≤ 2% of premium, OI and volume above the chain's median near ATM; drop anything else.
3. Premium: debit structures where IV rank is low; credit structures (always hedged) where IV rank is high; never naked selling.
4. Max loss first: lots × max loss per lot ≤ the agent's risk budget per trade. Lot sizes come from the dated rules table.
5. Greeks check: delta matches the view; theta and vega fit the horizon (intraday: avoid buying far OTM late in the day).

Data rule: every number comes from a CLI output with a `snapshot_id`. If data is missing or stale, say so and lower confidence or skip.

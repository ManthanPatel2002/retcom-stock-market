# Commodity Derivatives

## Summary
Indian commodity derivatives trade mainly on **MCX** (metals, energy) and **NCDEX** (agri),
with commodity segments also on NSE and BSE. They have been regulated by **SEBI since
September 2015** (when the Forward Markets Commission merged into SEBI). Products are
**futures** and **options on futures / options in goods**, on gold, silver, crude oil,
natural gas, copper, zinc, aluminium, and agri items (some agri contracts are suspended by
SEBI from time to time). Contracts may be **cash-settled or physically delivered**.
Trading hours run into the night (up to 23:30/23:55 IST) to overlap with global markets.
**CTT** (commodity transaction tax) applies to non-agri contracts. Prices follow global
benchmarks (COMEX, LME, NYMEX/ICE) converted to INR plus import duties.

## Detailed explanation
| Item | Detail **[Changes often]** |
|---|---|
| Exchanges | MCX (dominant), NCDEX (agri), NSE, BSE |
| Hours | Non-agri 09:00–23:30 (23:55 when US daylight saving is off); agri 09:00–17:00 (some until 21:00) |
| Examples | Gold (1 kg), Gold Mini (100 g), Gold Petal (1 g), Silver (30 kg), Silver Mini (5 kg), Crude Oil (100 barrels), Crude Mini (10 bbl), Natural Gas (1,250 mmBtu), Copper (2,500 kg) |
| Settlement | Bullion: physical delivery (gold/silver) or cash per contract; energy: cash settled vs NYMEX; base metals: physical |
| Options | Options on futures and options in goods (devolve into futures/delivery) |
| Margins | SPAN + ELM, plus delivery-period margins; additional margins in volatility |
| Taxes | CTT 0.01% on sell side of non-agri futures; 0.05% on option premium (sell); agri commodities exempt |
| Price limits | Daily price ranges per commodity, expandable (e.g., 4% → 6% → 9%) |
| Regulation | SEBI; position limits per client/member; agri contracts sometimes suspended to control inflation |

### Price drivers
- Gold: USD, US real interest rates, central-bank buying, INR, import duty, festival demand.
- Crude oil: OPEC+ supply, global demand, geopolitics, USD, inventories (EIA weekly).
- Base metals: China demand, LME inventories, global PMI.
- Agri: monsoon, MSP, export/import policy, stock limits.

## Formulas / examples (INR)
```
INR_landed_gold_price_per_10g ≈ (spot_USD_per_oz / 31.1035 × 10) × USDINR × (1 + import_duty + AIDC) × (1 + GST?)   # GST applies to physical sales, not to futures price
contract_value = price × multiplier            # e.g., Gold Mini: price per 10 g × 10
pnl = (exit − entry) × quantity_units × lots × direction
basis = futures − spot ;  cost of carry like equity futures (no dividend; storage/insurance instead)
CTT_futures_sell = 0.0001 × contract_value
```
Example: Crude Oil futures at ₹6,000/bbl, 100 bbl → contract value ₹6,00,000. A ₹150 move
= ₹15,000 P&L. Margin (say 30%) ≈ ₹1,80,000 **[Uncertain — exchange sets margins]**.

## How to use it in trading/investing
- Deeper coverage: [gold & silver](../11-commodities/gold-silver.md), [crude oil & natural gas](../11-commodities/crude-oil-natural-gas.md),
  [base metals](../11-commodities/base-metals.md), [commodity traders' strategies](../11-commodities/commodity-traders-strategies.md),
  [commodity ↔ market linkages](../11-commodities/commodity-market-linkages.md).
- Global benchmarks: COMEX gold GC 100 oz, silver SI 5,000 oz, copper HG 25,000 lb; NYMEX WTI
  1,000 bbl; ICE Brent 1,000 bbl; LME 3-month metals (copper/aluminium/zinc 25 t lots) **[Changes often]**.
- **[Strategy]** Trend-following works historically better in commodities than mean-reversion
  (managed-futures evidence, e.g., Moskowitz, Ooi & Pedersen 2012 "time-series momentum").
- Gold as a portfolio hedge — via gold ETFs/funds for investors; futures for traders.
- Watch overnight risk: Indian commodity prices react to US data released during IST evening.

Agri contracts and the SEBI suspension: see [agricultural commodities](../11-commodities/agricultural-commodities.md).

## Common mistakes
- Forgetting physical delivery obligations near expiry.
- Ignoring USD-INR in price analysis.
- Oversized positions — commodity contracts are large and volatile.

## Sources
- MCX — Products and contract specifications: https://www.mcxindia.com/products
- NCDEX: https://www.ncdex.com/
- SEBI — Commodity derivatives regulation (FMC merger 2015): https://www.sebi.gov.in/
- NSE — Commodity derivatives: https://www.nseindia.com/market-data/commodity-derivatives
- Moskowitz, T., Ooi, Y. H., Pedersen, L. (2012), "Time Series Momentum", *Journal of Financial Economics* 104(2)
- World Gold Council — India gold market: https://www.gold.org/

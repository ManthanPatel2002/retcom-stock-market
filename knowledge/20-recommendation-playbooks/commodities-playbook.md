# Commodities Playbook (MCX futures: bullion, energy, base metals)

## Summary
Indian commodity trading happens mostly on **MCX futures** (gold, silver, crude oil, natural
gas, copper, zinc, aluminium and mini/micro versions). Prices follow **global benchmarks**
(COMEX, NYMEX, LME, ICE) converted at **USD/INR**, plus import duties. Trading runs into the night
(09:00–23:30/23:55 IST), so **US data releases** move positions while Indian equity is closed.
The best-documented edge in commodities is **trend following / time-series momentum** across
many markets (Moskowitz, Ooi & Pedersen 2012), with seasonality and carry as secondary signals.
Contract specs and basics: [commodity derivatives](../07-other-instruments/commodity-derivatives.md),
[commodity traders](../11-commodities/commodity-traders-strategies.md), drivers in
[11-commodities](../11-commodities/commodity-market-linkages.md). Agricultural futures in India
are largely suspended (SEBI, since Dec 2021, extended) **[Changes often]**.

## Detailed explanation

### 1. Contract maths (code-ready)
```
contract_value = price × multiplier          (multiplier = units per lot, e.g. crude 100 bbl → ₹ per bbl × 100;
                                               gold 1 kg quoted per 10 g → multiplier 100; check MCX spec file)
tick_value     = tick_size × multiplier
pnl            = (exit − entry) × multiplier × lots × direction − costs
INR_parity     = global_price × USDINR × (1 + import_duty + other levies) / unit_conversion   (bullion)
basis          = MCX_price − INR_parity      (premium/discount signals local demand)
```
Costs: CTT 0.01% on sell side for non-agri futures; exchange charges; GST; stamp **[Changes often]**.

### 2. Universe and liquidity
Trade the most liquid contract month only (near month; roll 3–5 days before the expiry or the
start of the delivery-margin period). Prefer **mini/micro** contracts for small accounts
(Gold Mini/Petal/Guinea, Silver Mini/Micro, Crude Mini, Natural Gas Mini) so that 1 lot fits the
risk budget.

### 3. Regime and signals **[Strategy — validate]**
| Signal | Rule | Use |
|---|---|---|
| Trend (primary) | Donchian 55-day breakout or 50/200 SMA trend, on continuous back-adjusted series | Entries in trend direction |
| Time-series momentum | sign of 12-month return (ex last month), vol-scaled | Direction filter |
| Carry / curve | backwardation (near > far) favours longs; steep contango favours shorts or no long | Tilt |
| Seasonality | Gold: Indian wedding/festival demand (Oct–Dec, Apr–May); natural gas: winter demand; crude: US driving season | Weak tilt only |
| Macro | DXY, US real yields (gold), China data (base metals), OPEC+ (crude), USDINR | Context and event filter |
| Positioning | CFTC COT (managed-money extremes) | Contrarian warning at extremes |

### 4. Levels, sizing and events
```
stop   = 2–3 × ATR(20) from entry (Turtle-style N) or structure ; trail: 20-day opposite Donchian or chandelier 3×ATR
target = none for trend system (trail) ; for swing setups 2R–3R
lots   = floor(risk_inr / (stop_distance × multiplier))     # risk 0.5–1% of commodity capital
margin check: initial margin (SPAN + ELM) + 2× daily ATR × multiplier buffer ≤ 50% of commodity capital
portfolio: correlated groups (gold–silver, crude–natural gas weakly, copper–zinc–aluminium) count as one for heat
events (IST): US CPI, NFP, FOMC (bullion); EIA crude inventories Wednesday ~20:00/21:00, OPEC+ (energy);
              natural-gas storage Thursday ~20:00/21:00; China PMI/trade (metals) → no new entries 15 min before;
              existing stops stay (gap risk accepted and sized for)
```

### 5. Output additions
Contract (symbol, expiry), multiplier, tick value, margin needed, ₹ value per 1% move, session
note (prices move after 15:30 IST), next rollover date, linked global benchmark and USDINR.

## Formulas / examples (INR)
**Crude Mini (10 bbl)**: price ₹6,200/bbl, ATR(20) ₹160. Donchian-55 breakout long at ₹6,210. Stop 2 ×
ATR = ₹320 → ₹5,890. Risk per lot = 320 × 10 = **₹3,200**. Commodity capital ₹3,00,000, risk 1% = ₹3,000 →
lots = floor(3,000 / 3,200) = **0** → reduce to a 1.75 × ATR stop (₹280 → ₹2,800/lot) only if the backtest
supports it; otherwise no trade. A full Crude (100 bbl) lot would carry ₹32,000 of risk: >10% of this account.

**Gold parity**: COMEX US$ 2,650/oz, USDINR 88.0, import duty + AIDC 6% **[Changes often]**:
per 10 g = 2,650 × 88 / 3.1103 × 1.06 ≈ **₹79,500**. MCX at ₹80,300 → premium ≈ 1.0% (strong local
demand or rupee hedging flows) **[illustrative inputs]**.

## How to use it in trading/investing
- Run a small diversified trend portfolio (bullion, energy, base metals) with vol-parity sizing, rather
  than single "tips".
- Warn users that positions are exposed overnight to US data, and show the next high-impact event time.

## Common mistakes
- Sizing by margin (5–15% of notional) instead of by stop distance: leverage of 10–20×.
- Trading big contracts with small accounts (use mini/micro).
- Holding into the delivery period accidentally.
- Ignoring USD/INR: MCX gold can rise while COMEX falls if the rupee weakens.

## Sources
- MCX — Contract specifications and circulars: https://www.mcxindia.com/products
- SEBI — Suspension of agri futures (Dec 2021, extensions): https://www.sebi.gov.in/
- Moskowitz, T., Ooi, Y. H., Pedersen, L. (2012), "Time Series Momentum", *J. Financial Economics* 104(2).
- Erb, C. & Harvey, C. (2006), "The Strategic and Tactical Value of Commodity Futures", *Financial Analysts Journal* 62(2).
- CFTC — Commitments of Traders: https://www.cftc.gov/MarketReports/CommitmentsofTraders/index.htm
- EIA — weekly petroleum and natural-gas storage reports: https://www.eia.gov/

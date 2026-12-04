# Commodity Trading Basics and Strategies of Profitable Commodity Traders

## Summary
Commodity trading is mostly done through **futures** (and options on futures): standardised
contracts with **margin**, **daily mark-to-market**, **expiry/rollover** and sometimes
**physical delivery**. Returns come from three parts: **spot price change, roll yield
(contango/backwardation) and collateral interest**. The most consistent profitable approach
historically is **trend following** across many commodities (the Turtles, Dunn, Winton,
Man AHL — "time-series momentum"), followed by **fundamental/supply-demand trading**
(Jim Rogers' long supercycle bets, Paul Tudor Jones's discretionary macro) and **spread/
seasonal trading**. Common rules: small risk per trade (≤1–2%), volatility-based sizing,
diversification across sectors, and strict stops because commodity gaps can be violent
(negative oil 2020, nickel squeeze 2022, silver −27% in two days Jan 2026). Indian contract
details are in [commodity derivatives](../07-other-instruments/commodity-derivatives.md).

## Detailed explanation

### Futures mechanics
| Concept | Meaning |
|---|---|
| Contract spec | Underlying, lot size, quotation unit, tick, expiry, settlement (cash/physical), delivery centre |
| Initial margin | SPAN-based deposit (often 5–15% of notional on MCX for metals/energy **[Changes often]**) + ELM |
| Mark-to-market | Daily P&L settled in cash; margin calls if equity < maintenance |
| Rollover | Close near-month and open next month before expiry/delivery period |
| Basis | Spot − futures |
| Contango | Futures > spot: rolling long positions loses (negative roll yield) |
| Backwardation | Futures < spot: rolling long earns positive roll yield |
| Open interest & COT | CFTC Commitments of Traders (weekly, US): commercials (hedgers) vs managed money |

### Strategies of profitable commodity traders
| Trader / style | Rules / approach | Evidence/record |
|---|---|---|
| **Turtles / Richard Dennis** — trend following | 20/55-day Donchian breakouts, 2N ATR stop, 1% risk unit, pyramid ½N, max 4 units, correlation caps ([details](../09-global-traders/trend-followers.md)) | Strong 1983–88 **[Uncertain — exact]**; trend following positive across 100+ years (Hurst et al. 2017) |
| **Ed Seykota** — systematic trend | EMA crossovers/breakouts, 1–5% risk, "ride winners" | Market Wizards accounts **[Uncertain]** |
| **Jim Rogers** — fundamental long-term | Co-founded Quantum (1973); 1998 launched **Rogers International Commodity Index**; called the 2000s **commodity supercycle**: buy when supply has been under-invested for years (low prices → no new mines → shortage) | Index rose strongly 1998–2008 **[Fact]**; book *Hot Commodities* (2004) |
| **Paul Tudor Jones** — discretionary macro | Started in cotton; 5:1 reward/risk, 200-DMA filter, never average losers; trades catalysts | 1987 crash call **[Fact]** |
| **Larry Williams** — short-term | Volatility breakouts, seasonals, COT commercials positioning | 1987 World Cup 11,376% **[Fact — contest]** |
| **Spread/seasonal traders** | Calendar spreads (e.g., natural gas winter vs summer), crack spreads, crush spreads, gold/silver ratio | Practitioner evidence; lower volatility |
| **Producers/consumers (hedgers)** | Lock prices; not profit-seeking speculation | — |

### Rules that most profitable commodity traders share **[Opinion — synthesis]**
1. Trade **many** uncorrelated markets (metals, energy, agri) — single-commodity bets blow up.
2. Size by **volatility** (ATR), not by lots or notional.
3. Risk **≤ 1–2% of equity** per trade; total open risk ≤ 10–20%.
4. Respect **trend**: don't short a commodity just because it "looks high".
5. Know **contract calendar**: first notice day, delivery period, expiry.
6. Watch **fundamental extremes**: inventories, COT positioning, curve shape.
7. Keep a **trade journal**; review win rate, average win/loss, max drawdown monthly.

## Formulas / examples (INR)
```
futures_total_return ≈ spot_return + roll_yield + collateral_yield
roll_yield_annual ≈ (F_near − F_far) / F_far × (365 / days_between)      # > 0 in backwardation
lots = floor(risk_pct × equity / (stop_distance × multiplier))
COT_index = (net_commercial − min_3y) / (max_3y − min_3y) × 100        # Williams-style; >80 bullish
```
Example (MCX Gold Mini, 100 g, quoted per 10 g): equity ₹10,00,000, risk 1% = ₹10,000; ATR
₹900/10 g; stop 2×ATR = ₹1,800 → risk per lot = 1,800 × 10 = ₹18,000 > ₹10,000 → **0 lots**;
use Gold Petal/Guinea or ETF instead — position sizing tells you the contract is too big.
Example (roll yield): crude near ₹6,500, next month ₹6,600 (contango, 30 days) → roll yield ≈
−100/6,600 × 365/30 = **−18.4% a year** drag for a long holder.

## How to use it in trading/investing
- **[Strategy]** Retcom commodity module: trend-following signals on MCX gold, silver, crude,
  natural gas, copper, zinc, aluminium with ATR sizing and sector caps; backtest with roll
  and costs (CTT 0.01% sell on futures).
- **[Strategy]** Use commodity trends as **features** for equity sector models (see linkages).

## Common mistakes
- Holding long futures in steep contango for months.
- Ignoring delivery obligations on MCX bullion/base metals.
- Oversizing because margin is small relative to notional.

## Sources
- CFTC — Commitments of Traders reports: https://www.cftc.gov/MarketReports/CommitmentsofTraders/index.htm
- CME Group — Futures fundamentals (education): https://www.cmegroup.com/education/courses/introduction-to-futures.html
- MCX — Products and margin information: https://www.mcxindia.com/products
- Rogers, J. *Hot Commodities* (2004)
- Hurst, B., Ooi, Y. H., Pedersen, L. (2017), "A Century of Evidence on Trend-Following Investing": https://www.aqr.com/Insights/Research/Journal-Article/A-Century-of-Evidence-on-Trend-Following-Investing
- Erb, C. & Harvey, C. (2006), "The Strategic and Tactical Value of Commodity Futures", *Financial Analysts Journal* 62(2)
- Schwager, J. *Market Wizards* (1989)
- Faith, C. *Way of the Turtle* (2007)

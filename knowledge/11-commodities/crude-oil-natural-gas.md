# Crude Oil and Natural Gas

## Summary
**Crude oil** is the world's most important commodity (~100 million barrels/day). Global
benchmarks are **Brent** (North Sea, ICE), **WTI** (US, NYMEX/CME) and **Dubai/Oman** (Middle
East sour crude, basis of the **Indian basket**: roughly 75% sour Dubai/Oman + 25% sweet Brent
**[Changes often]**). Supply is shaped by **OPEC+** (Saudi Arabia, Russia and others), US shale
and geopolitics; demand by global growth (China, India, US). Prices have moved through huge
cycles: **$3 → $12 (1973), $39 (1980), $10 (1986/1998), $147 (Jul 2008), negative WTI
(20 Apr 2020), $139 Brent intraday (Mar 2022)** and the **March 2026 Strait of Hormuz shock**
(Indian basket record **$156.29** on 19 Mar 2026). **Natural gas** is regional: **Henry Hub**
(US), **TTF** (Europe), **JKM** (Asian LNG). India imports ~85–90% of its crude and ~half of its
gas, so oil is the single most important commodity for Indian markets.

## Detailed explanation

### Production and trading
- **[Fact]** Top producers: US (~13 mb/d crude), Saudi Arabia, Russia, Canada, Iraq, China, UAE.
  OPEC+ sets quotas monthly; Saudi Arabia is the swing producer.
- **[Fact]** ~20% of world oil passes through the **Strait of Hormuz**; about half of India's crude imports do.
- **[Fact]** Contracts: NYMEX WTI (1,000 bbl, physical at Cushing), ICE Brent (1,000 bbl, cash-settled
  vs Brent index), MCX Crude Oil (100 bbl, cash-settled on NYMEX WTI) and Crude Mini (10 bbl);
  MCX Natural Gas (1,250 mmBtu) and Mini (250 mmBtu) settled on NYMEX Henry Hub **[Changes often]**.
- India: ONGC/Oil India (upstream, ~13% of needs), refiners (Reliance, IOC, BPCL, HPCL, MRPL),
  retail fuel prices under OMCs (de-regulated in law but politically managed).
- Futures curve: **backwardation** (near > far) = tight market; **contango** (far > near) = surplus/storage.

### Price drivers
| Driver | Effect |
|---|---|
| OPEC+ cuts/increases | Cuts ↑ price (e.g., Saudi voluntary cuts 2023) |
| Global growth / China demand | Recession ↓ (2008, 2020) |
| US shale output and rig count | Shale growth capped prices 2014–2019 |
| Inventories (EIA weekly report, Wednesdays) | Draws ↑, builds ↓ |
| Geopolitics/war (Middle East, Russia) | Supply-risk premium ↑ |
| US dollar | Stronger USD usually ↓ |
| Refining margins/cracks | Affect demand for crude |
| Energy transition / EVs | Long-term demand ↓ (debated) |
| Gas: weather (heating/cooling), LNG capacity, storage, Russian pipeline flows | Very seasonal and volatile |

### 100-year history (USD/bbl, approx.)
| Period | Price | Event |
|---|---|---|
| 1930s–1960s | $1–3 | Texas Railroad Commission, Seven Sisters; OPEC founded 1960 |
| Oct 1973 | $3 → $12 | Arab oil embargo |
| 1979–80 | → $39 | Iranian revolution, Iran–Iraq war |
| 1986 | → $10 | Saudi Arabia floods market |
| 1990 | $17 → $41 | Iraq invades Kuwait |
| 1998 | ~$10 | Asian crisis |
| Jul 2008 | **$147** | China boom, speculation; then $36 (Dec 2008) |
| 2011–14 | ~$100–125 | Arab Spring, Libya |
| 2014–16 | $115 → **$27** | Shale boom, OPEC price war |
| 20 Apr 2020 | WTI **−$37.63** | COVID, storage full at Cushing (contract expiry) |
| Mar 2022 | Brent **$139** intraday | Russia–Ukraine |
| Jun 2025 | Spike on Israel–Iran strikes | Short-lived |
| Mar 2026 | Indian basket **$156.29** (19 Mar), March avg $111.4 | US–Israel strikes on Iran; Hormuz disrupted |
| Dec 2026 | Brent ~$96 (3 Dec 2026) | Still elevated vs pre-war ~$65–70 **[as of Dec 2026]** |
**Natural gas**: Henry Hub ~$15 (2005 hurricanes), $13 (2008), $1.6–2 (2012, 2020, 2024
shale glut), $9.7 (Aug 2022); European **TTF ~€340/MWh (Aug 2022)** after Russia cut supplies.

## Formulas / examples (INR)
```
indian_basket ≈ 0.75 × avg(Dubai, Oman) + 0.25 × Brent      # weights revised yearly
crack_spread_321 = (2 × gasoline + 1 × diesel − 3 × crude) / 3    # $/bbl, refinery margin proxy
GRM ≈ (value of products − crude cost) / barrels
MCX_crude_pnl = Δprice_INR_per_bbl × 100 × lots
calendar_spread = price_month2 − price_month1       # > 0 contango, < 0 backwardation
gas_price_INR_per_mmbtu = HenryHub_USD × USDINR
```
Example: MCX crude at ₹6,500/bbl; buy 1 lot (100 bbl = ₹6.5 lakh notional); a $3 move at
USD/INR 88 ≈ ₹264/bbl → P&L ≈ **₹26,400** per lot.
Example (India macro): a $10/bbl rise ≈ CAD +0.43% of GDP (RBI) and higher OMC under-recoveries
if retail prices are frozen.

## How to use it in trading/investing
- **[Strategy]** Use Brent trend (e.g., 50-day vs 200-day) and calendar spread as inputs to
  sector tilts (OMCs/paints/airlines vs upstream).
- **[Strategy]** Event calendar: OPEC+ meetings, EIA weekly inventories (Wednesday ~20:00/21:00
  IST), US CPI/Fed, Middle East escalation.
- Trend-following on energy futures historically works (big trends), but gaps on news are huge — size small.

## Common mistakes
- Comparing MCX crude (WTI-based) with Indian basket (Dubai-heavy) without spread adjustment.
- Holding expiring futures into delivery/settlement anomalies (Apr 2020).
- Forgetting that OMC profits depend on government pricing decisions, not only crude.

## Sources
- EIA — Oil and petroleum products explained: https://www.eia.gov/energyexplained/oil-and-petroleum-products/
- EIA — Weekly Petroleum Status Report: https://www.eia.gov/petroleum/supply/weekly/
- PPAC (Petroleum Planning & Analysis Cell, India) — Indian basket prices: https://ppac.gov.in/
- OPEC — Monthly Oil Market Report: https://www.opec.org/opec_web/en/publications/338.htm
- MCX — Energy contract specifications: https://www.mcxindia.com/products/energy
- CME Group — WTI crude futures specs: https://www.cmegroup.com/markets/energy/crude-oil/light-sweet-crude.contractSpecs.html
- Business Today — Indian crude basket hits $146 (Mar 2026): https://www.businesstoday.in/markets/stocks/story/indian-crude-oil-basket-hits-14609-per-barrel-how-it-will-impact-india-521352-2026-03-19
- Business Today — Why Indian basket at $143 is costlier than Brent (Mar 2026): https://www.businesstoday.in/latest/economy/story/bt-explainer-why-indian-basket-crude-oil-at-143-a-barrel-is-more-expensive-than-brent-and-wti-521040-2026-03-17
- Federal Reserve History — Oil shock of 1973–74: https://www.federalreservehistory.org/essays/oil-shock-of-1973-74
- Yergin, D. *The Prize: The Epic Quest for Oil, Money & Power* (1991)

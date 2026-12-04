# Base Metals: Copper, Zinc, Aluminium, Nickel, Lead

## Summary
Base metals are **industrial metals** whose prices track the global manufacturing and
construction cycle, especially **China (~50–55% of world demand)**. Global price discovery is
on the **London Metal Exchange (LME)** (3-month forward contracts, ring trading since 1877)
and **COMEX** copper (New York), with Shanghai Futures Exchange (SHFE) also large. India
trades them on **MCX** (Copper, Zinc, Aluminium, Lead, Nickel and their minis) settled in INR.
**Copper** ("Dr. Copper") is the bellwether for global growth and now the **energy transition**
(EVs, grids, data centres); it set a record of **$13,618/t on LME on 29 Jan 2026**. Famous
episodes: Sumitomo copper scandal (1996), the 2006–08 and 2021–22 commodity booms, and the
**LME nickel squeeze (8 Mar 2022)** when nickel doubled to $100,000/t intraday and the LME
cancelled trades. Indian stocks: Hindalco/Nalco (aluminium), Hindustan Zinc/Vedanta (zinc,
lead, silver), Hindustan Copper, steelmakers (zinc for galvanising).

## Detailed explanation

### Metal by metal
| Metal | Main uses | Top producers | Key drivers | India link |
|---|---|---|---|---|
| **Copper** | Wiring, power grids, EVs (~80 kg/EV), construction, electronics | Chile, Peru, DRC, China; refined: China | China property/grid capex, mine disruptions (Chile/Peru strikes, Panama mine closure 2023), USD, US tariffs (2025 COMEX premium) | Hindustan Copper, Hindalco (Birla Copper), Vedanta (Sterlite smelter closed 2018); cable makers (Polycab, KEI) hurt by rising copper unless passed on |
| **Aluminium** | Packaging, autos, aircraft, power lines | China (~58%), India (#2), Russia | Power/coal prices (smelting is energy-intensive: ~14 MWh/t), China output cap (45 Mt), sanctions on Russia | Hindalco, Nalco, Vedanta |
| **Zinc** | Galvanising steel (~50%), alloys | China, Peru, Australia, India | Steel production, mine supply, smelter closures (Europe energy crisis 2022) | Hindustan Zinc (world's 2nd largest integrated zinc producer) |
| **Nickel** | Stainless steel (~65%), EV batteries | **Indonesia** (~50%+), Philippines, Russia | Indonesian supply surge (2020s) → prices fell; battery chemistry shifts (LFP) | Few listed Indian plays |
| **Lead** | Lead-acid batteries (~80%) | China, Australia, US | Auto/inverter batteries, recycling | Hindustan Zinc; Exide/Amara Raja (cost input) |

### LME, COMEX, MCX
- **[Fact]** LME: 3-month contract as benchmark; **warehouse stocks** and **cancelled warrants**
  (metal earmarked for withdrawal) watched for tightness; LME owned by HKEX since 2012.
- **[Fact]** COMEX copper HG: 25,000 lb, quoted in US cents/lb (1 t = 2,204.62 lb).
- **[Fact]** MCX: Copper 2,500 kg, Zinc 5 t, Aluminium 5 t, Lead 5 t, Nickel 1.5 t (lot sizes
  **[Changes often]**); prices per kg in INR; daily price limits; delivery-based settlement.

### 100-year history highlights (USD/t, approx.)
| Period | Event |
|---|---|
| 1930s | Depression: copper ~$0.05/lb (~$110/t) |
| 1960s–74 | Vietnam war demand, 1974 commodity spike |
| 1980s–2002 | Long bear market; copper ~$1,300–3,000/t |
| 1996 | **Sumitomo** trader Hamanaka's copper corner collapses — ~$2.6bn loss; copper −25% |
| 2003–08 | **China supercycle**: copper $1,600 → $8,900 (2008); zinc record ~$4,580 (2006); nickel $50,000+ (2007) |
| 2008 | GFC: copper −65% in 6 months |
| 2011 | Copper ~$10,190 |
| 2015–16 | China slowdown: copper ~$4,300 |
| 2021–22 | Post-COVID stimulus + energy crisis: copper ~$10,700; **aluminium record ~$4,073 (Mar 2022)**; **nickel squeeze to $100,000 (8 Mar 2022)** |
| May 2024 | Copper > $11,000 (AI/data-centre and supply narrative) |
| 2025 | US tariffs on copper → COMEX trades at large premium to LME |
| 29 Jan 2026 | **LME copper record $13,618/t** |
| Dec 2026 | LME copper ~$12,470/t (−8% from record) [as of early Dec 2026] |

## Formulas / examples (INR)
```
COMEX_usd_per_t = cents_per_lb / 100 × 2204.62
MCX_copper_INR_per_kg ≈ LME_usd_per_t / 1000 × USDINR × (1 + import_duty) + premiums
copper_gold_ratio = copper_usd_lb / gold_usd_oz      # tracks US 10Y yield/growth expectations
LME_spread = cash − 3M     # > 0 backwardation (tight), < 0 contango
```
Example: LME copper $12,000/t, USD/INR 88, duty 5% → ₹12 × 88 × 1.05 ≈ **₹1,109/kg**
(MCX adds local premiums) **[illustrative]**.
Example (cost impact): a cable maker using 50,000 t copper/yr; copper +10% ($1,200/t) → raw
material cost **+$60m (~₹528 cr)**, to be passed on with a lag.

## How to use it in trading/investing
- **[Strategy]** Copper trend + China PMI + LME stocks as a "global cyclical" regime input:
  rising copper → favour metals, capital goods; falling → defensives.
- **[Strategy]** Sector rules: aluminium price minus coal/power cost drives Hindalco/Nalco
  margins; zinc + silver drive Hindustan Zinc earnings.
- See [commodity-market linkages](commodity-market-linkages.md) for directional tables.

## Common mistakes
- Using LME price for MCX trades without INR, duty and premium adjustments.
- Ignoring Chinese policy (stimulus, output caps) — the biggest swing factor.
- Assuming high metal prices = higher profits for users (e.g., cable makers, auto) — opposite.

## Sources
- LME — Metals and contract specifications: https://www.lme.com/en/metals
- LME — Nickel market events of March 2022 (independent review): https://www.lme.com/en/news-and-events/press-releases
- CME Group — COMEX copper specs: https://www.cmegroup.com/markets/metals/base/copper.contractSpecs.html
- MCX — Base metals: https://www.mcxindia.com/products/base-metals
- International Copper Study Group — Market data: https://icsg.org/
- Advisor Perspectives — Metals rally: gold, silver, copper records (Jan 2026): https://www.advisorperspectives.com/articles/2026/01/14/blistering-metals-sends-gold-silver-copper-records
- S&P Global — Gold, silver prices surge to new highs; copper record (Feb 2026): https://www.spglobal.com/market-intelligence/en/news-insights/research/2026/02/consensus-price-forecasts-gold-silver-prices-surge-to-new-highs
- USGS — Mineral Commodity Summaries: https://www.usgs.gov/centers/national-minerals-information-center/mineral-commodity-summaries

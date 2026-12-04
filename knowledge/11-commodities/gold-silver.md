# Gold and Silver

## Summary
**Gold** is mainly a **monetary and investment asset** (jewellery ~45–50% of demand, investment
~25%, central banks ~20%+ since 2022, technology ~7%); **silver** is both a precious metal and an
**industrial metal** (~55–60% industrial demand: solar PV, electronics). Global price discovery
is in **London (LBMA OTC spot, the "London fix")** and **COMEX** futures (New York); India trades
them on **MCX** (and as ETFs, gold funds, physical, and Sovereign Gold Bonds — no new issues
since Feb 2024). Key drivers: **US real interest rates, the US dollar, central-bank buying,
inflation and crisis fear**, plus INR and Indian import duty for local prices. Over 100 years
gold went from a **fixed $20.67/oz (1934: $35)** to an all-time high of **~$5,589/oz on
28 Jan 2026**; silver peaked at **~$121 spot ($116.86 COMEX)** the same day. Both then
**crashed on 30 Jan 2026** (gold −9–12%, silver −28–36%) and slid through 2026 on a hawkish Fed:
**gold ~$3,750 and silver ~$46 on 3 Dec 2026** (see [market snapshot 2026](../10-global-markets/market-snapshot-2026.md)).

## Detailed explanation

### Production and trading
- **[Fact]** Gold mine supply ~3,600 t/yr (China, Russia, Australia, Canada, US, Ghana) +
  recycling ~1,200 t. Above-ground stock ~210,000+ t. India imports nearly all its gold
  (~700–800 t/yr demand).
- **[Fact]** Silver: ~830 Moz mined/yr, ~70% as a **by-product** of lead–zinc, copper and gold
  mines (Mexico, Peru, China) → supply responds slowly to price. Hindustan Zinc (Vedanta) is a
  top-5 global silver producer. Market in deficit since 2021 (Silver Institute).
- Venues: LBMA (London OTC, 400-oz bars), **COMEX GC** (100 oz) and **SI** (5,000 oz),
  Shanghai Gold Exchange, **MCX** (Gold 1 kg, Mini 100 g, Guinea 8 g, Petal 1 g; Silver 30 kg,
  Mini 5 kg, Micro 1 kg) **[Changes often]**.
- Indian price ≈ international price × USD/INR + **import duty** (cut from 15% to **6%** in
  July 2024 Budget **[Changes often]**) + GST 3% on physical.

### Price drivers
| Driver | Direction | Note |
|---|---|---|
| US real yields (10Y TIPS) | ↑ yields → gold ↓ | Strong inverse link 2006–2021; weakened 2022–26 as central banks bought |
| US dollar (DXY) | ↑ USD → gold ↓ | Priced in USD |
| Central-bank buying | ↑ | >1,000 t/yr 2022–2024 (WGC); de-dollarisation after Russia reserve freeze |
| Inflation / currency debasement | ↑ | 1970s; 2020s fiscal worries |
| Crisis / war / fear | ↑ | 2008, 2020, 2022, Mar 2026 |
| Indian demand (weddings, Akshaya Tritiya, Diwali), import duty | local premium/discount | |
| Silver extra: industrial demand (solar), Gold/Silver ratio | | Silver ~1.5–2× gold's volatility |

### 100-year price history (USD/oz, approx.)
| Year | Gold | Silver | Event |
|---|---|---|---|
| 1934 | 20.67 → **35** (fixed) | ~0.5 | US Gold Reserve Act |
| 1944–71 | 35 (Bretton Woods) | 0.9–1.8 | |
| 15 Aug 1971 | Nixon ends dollar convertibility | | Gold floats |
| Jan 1980 | **850** peak | **49.45** (Hunt brothers' corner, "Silver Thursday" Mar 1980) | Inflation 14%, Iran, Afghanistan |
| 1980–2001 | Bear market, low ~**252** (1999) | ~4 | Volcker high rates, central-bank selling |
| 2001–11 | Bull: **1,921** (Sep 2011) | **~49.8** (Apr 2011) | China, ETFs (GLD 2004), QE |
| 2011–15 | −45% to ~1,050 | ~14 | Taper, strong dollar |
| Aug 2020 | **2,075** | ~29 | COVID, zero rates |
| 2022–24 | Central-bank buying; **>2,700** (Oct 2024) | ~35 | |
| Oct 2025 | **>4,000** | **>50** (beat 1980/2011 highs) | Fed cuts, debt worries, tariffs **[Fact — approx.]** |
| 28 Jan 2026 | **~5,589 record** | **~121 spot / 116.86 COMEX record** | Geopolitics, Fed-independence fears, leveraged buying |
| 30 Jan 2026 | −9–12% in a day | −28–36% in a day (85.29 COMEX) | Warsh Fed nomination; CME margin hikes; deleveraging |
| Nov–Dec 2026 | ~3,455 (late Nov) → ~3,750 (3 Dec) | ~38.7 → ~46 | Fed hike expectations, strong USD, AI-stock selloff |
- **[Fact]** In INR, gold rose from ~₹63 per 10 g (1950) to ~₹1,500 (1980s), ~₹30,000 (2012),
  above ₹1,00,000 (2025) **[approx.; INR series from RBI/IBJA]**.

## Formulas / examples (INR)
```
india_gold_per_10g = spot_usd_oz / 31.1035 × 10 × USDINR × (1 + import_duty) [× (1 + 0.03 GST) for physical]
gold_silver_ratio = gold_usd_oz / silver_usd_oz        # historical range ~30–125; avg ~60–70 since 1970s
real_yield = US10Y_nominal − 10Y_breakeven_inflation    (or TIPS yield)
MCX_gold_mini_pnl = Δprice_per_10g × 10 × lots           # 100 g contract quoted per 10 g
```
Example: spot $4,000/oz, USD/INR 88, duty 6% → 4,000/31.1035×10 = $1,286 per 10 g × 88 =
₹1,13,170 × 1.06 = **₹1,19,960 per 10 g** (before GST).
Example: Gold/Silver ratio 90 → silver historically cheap vs gold [Opinion: mean-reversion
trades on the ratio have worked over long horizons, but the ratio can stay extreme for years].

## How to use it in trading/investing
- **[Strategy]** Portfolio hedge: 5–15% in gold (ETF/fund); gold is often up when equities fall in crises (2008 H2 is an exception — gold fell first on forced selling).
- **[Strategy]** Trend following works well on gold (long trends 2001–11, 2019–26).
- Indian stocks affected: jewellers (Titan, Kalyan — margins, inventory gains), gold-loan NBFCs
  (Muthoot, Manappuram — collateral value), Hindustan Zinc/Vedanta (silver).
  See [linkages](commodity-market-linkages.md).

## Common mistakes
- Chasing parabolic moves: silver's 1980, 2011 and Jan 2026 peaks were each followed by 30–60%+ crashes.
- Ignoring INR: Indian gold returns = USD gold return + rupee depreciation.
- Treating silver as "cheap gold" — it falls much harder in recessions (industrial demand).
- Buying physical jewellery as investment (making charges 8–25%, GST).

## Sources
- World Gold Council — Gold demand trends and Goldhub data: https://www.gold.org/goldhub
- LBMA — Precious metal prices: https://www.lbma.org.uk/prices-and-data/precious-metal-prices
- CME Group — COMEX gold and silver futures specs: https://www.cmegroup.com/markets/metals/precious/gold.contractSpecs.html
- Silver Institute — World Silver Survey: https://www.silverinstitute.org/
- MCX — Bullion contract specifications: https://www.mcxindia.com/products/bullion
- S&P Global — Consensus price forecasts, gold & silver surge to new highs (Feb 2026): https://www.spglobal.com/market-intelligence/en/news-insights/research/2026/02/consensus-price-forecasts-gold-silver-prices-surge-to-new-highs
- Advisor Perspectives — Metals rally sends gold, silver, copper to records (Jan 2026): https://www.advisorperspectives.com/articles/2026/01/14/blistering-metals-sends-gold-silver-copper-records
- Morningstar — Why did gold and silver prices plunge? (2026): https://global.morningstar.com/en-gb/markets/why-are-gold-silver-plunging
- CNBC — Gold's bad year is getting worse (Nov 2026): https://www.cnbc.com/2026/11/19/gold-prices-fall-fed-rates-dollar.html
- Federal Reserve History — Nixon ends convertibility (1971): https://www.federalreservehistory.org/essays/gold-convertibility-ends

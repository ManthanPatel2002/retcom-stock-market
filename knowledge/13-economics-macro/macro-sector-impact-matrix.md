# Macro → Sector Impact Matrix (code-ready)

## Summary
This file turns macro changes into **sector scores** that the engine can use for tilts and
filters. Each cell gives the **usual direction and strength** of a sector's relative
performance when the macro variable moves **up**: +2 strong positive, +1 positive, 0 neutral or
mixed, −1 negative, −2 strong negative. It also gives the typical **lag**. **[Opinion]** These are
practitioner tendencies drawn from economic logic and past Indian episodes. They are not laws,
and they must be validated with event studies on our own data before getting a large weight.
Macro inputs: [growth & inflation](growth-and-inflation.md),
[rates](monetary-policy-and-rates.md), [fiscal](fiscal-policy-and-budget.md),
[cycles & external](cycles-and-external-sector.md), [commodities linkages](../11-commodities/commodity-market-linkages.md),
[global factors](../10-global-markets/global-factors-india.md).

## Detailed explanation

### 1. Matrix (variable moves UP)
| Sector ↓ / Variable → | Repo & yields | CPI | Crude oil | INR weaker | Real GDP / PMI | Govt capex | Good monsoon | US growth / tech spend | US yields / DXY | China / metal prices | Credit growth |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Private banks | 0 (NIM ↑ early, growth ↓) | −1 | −1 | −1 | +2 | +1 | +1 | 0 | −1 (FPI) | 0 | +2 |
| PSU banks | −1 (bond MTM) | −1 | −1 | −1 | +2 | +1 | +1 | 0 | −1 | 0 | +2 |
| NBFCs / housing finance | −2 | −1 | −1 | −1 | +1 | 0 | +1 (rural NBFCs) | 0 | −1 | 0 | +1 |
| Insurance / AMCs / brokers | −1 | −1 | 0 | −1 | +1 | 0 | 0 | 0 | −1 | 0 | 0 |
| IT services | 0 | 0 | 0 | **+2** | 0 | 0 | 0 | **+2** | 0 | 0 | 0 |
| FMCG / staples | 0 | −1 (input) | −1 (packaging, freight) | −1 | +1 | 0 | **+2** (rural) | 0 | 0 | 0 | 0 |
| Autos (PV, 2W) | −1 (financing) | −1 | −1 | −1 (imports) | +2 | 0 | +2 (2W, tractors) | 0 | 0 | −1 (steel/aluminium) | +1 |
| Pharma (exports) | 0 | 0 | −1 (solvents) | +1 | 0 | 0 | 0 | +1 | 0 | −1 (API inputs) | 0 |
| Hospitals / healthcare services | 0 | 0 | 0 | 0 | +1 | 0 | 0 | 0 | 0 | 0 | 0 |
| Metals (steel, aluminium) | −1 | +1 | 0 | +1 | +1 | +2 | 0 | +1 | −2 (DXY ↑ → metals ↓) | **+2** | +1 |
| Oil upstream (ONGC, Oil India) | 0 | +1 | **+2** (windfall tax caps) | +1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Oil marketing (OMCs) | 0 | 0 | **−2** (if retail prices fixed) | −1 | +1 | 0 | 0 | 0 | 0 | 0 | 0 |
| Gas utilities (CGD) | 0 | 0 | −1 (LNG cost) | −1 | +1 | 0 | 0 | 0 | 0 | 0 | 0 |
| Cement | −1 | 0 | −1 (pet coke, diesel) | −1 | +1 | **+2** | +1 | 0 | 0 | 0 | +1 |
| Capital goods / infra / EPC | −1 | 0 | 0 | 0 | +2 | **+2** | 0 | 0 | 0 | 0 | +1 |
| Real estate | **−2** | −1 | 0 | 0 | +2 | +1 | 0 | 0 | −1 | 0 | +2 |
| Power / utilities | −1 (debt-heavy) | 0 | 0 | 0 | +1 (demand) | +1 | −1 (hydro, demand ↓ if cool) | 0 | 0 | 0 | 0 |
| Telecom | −1 | 0 | 0 | −1 (equipment) | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Specialty chemicals | 0 | 0 | −1 (feedstock) | +1 | +1 | 0 | +1 (agrochem) | +1 | 0 | −2 (China dumping when its demand is weak) | 0 |
| Paints | 0 | −1 | **−2** (crude derivatives) | −1 | +1 | 0 | +1 | 0 | 0 | 0 | 0 |
| Aviation | 0 | −1 | **−2** (ATF) | **−2** (lease, fuel in $) | +1 | 0 | 0 | 0 | 0 | 0 | 0 |
| Consumer durables / retail | −1 | −1 | −1 | −1 | +2 | 0 | +1 | 0 | 0 | −1 (copper) | +1 |
| Tyres | 0 | 0 | −2 (synthetic rubber, carbon black) | −1 | +1 | 0 | +1 | 0 | 0 | 0 | 0 |
| Fertilisers | 0 | 0 | −1 (gas; subsidy offsets) | −1 | 0 | 0 | +1 | 0 | 0 | 0 | 0 |
| Gold financiers / jewellers | 0 | +1 | 0 | +1 (INR gold price ↑) | 0 | 0 | +1 | 0 | −1 (gold ↓ if real yields ↑) | 0 | +1 |

**Typical lags [Opinion]**: rates → NBFC/realty stocks 0–3 months (market prices it ahead),
earnings 2–4 quarters. Crude → OMC/paint/aviation stocks immediate, margins 1–2 quarters.
INR → IT margins next quarter (hedges delay the effect). Monsoon → rural demand 1–3 quarters.
Govt capex → order inflows 1–2 quarters, revenue 4–8 quarters.

### 2. Scoring algorithm
```
for each macro variable v:
    z_v = (change of v over lookback L_v) / historical stdev of such changes      # standardise
    z_v = clip(z_v, −2, 2)
    surprise variant: use (actual − consensus) / stdev(surprises) for event days
sector_score_s = Σ_v  matrix[s][v] × z_v × weight_v
weights (start equal; later fit by regression of sector relative returns on z_v — out-of-sample only)
tilt: top 3 sectors by score → overweight / allow positional longs; bottom 3 → avoid new longs
```
Lookbacks L_v: rates/yields 3 months; CPI 3 months; crude 1 month; INR 1 month; PMI 3 months;
capex (budget/CGA YTD growth) 1 year; monsoon (cumulative rainfall vs LPA) season-to-date.

### 3. Known exceptions (keep in mind)
- **Banks and rates**: early in hikes, NIM gains (EBLR repricing) can outweigh growth worries;
  late in hikes, deposit costs catch up and credit costs rise.
- **Crude and OMCs**: depends on whether the government lets retail fuel prices move. Track
  the marketing margin, not crude alone.
- **Metals**: Indian steel prices follow global/China prices and import duties (safeguard duty
  2025) more than domestic GDP.
- **IT**: rupee gains are partly hedged; US tech spending and AI-driven deflation in services
  matter more than the rupee over a year.

## Formulas / examples (INR)
Snapshot (illustrative, Dec 2026): repo +75 bp in 3 months (z = +1.8), CPI y/y +0.6 pp in 3
months (z = +1.0), crude flat (z = 0), INR −4% (z = +1.5), PMI firm (z = +0.5), all other z = 0.
- NBFCs: −2×1.8 + −1×1.0 + −1×1.5 + 1×0.5 = **−5.6** → avoid new long positions.
- IT services: 0 + 0 + 2×1.5 + 0 = **+3.0** → favoured.
- Real estate: −2×1.8 − 1×1.0 + 0 + 2×0.5 = **−3.6** → avoid.

## How to use it in trading/investing
- Positional and long-term playbooks use sector scores as a ±1 confidence adjustment, never as
  the sole reason for a trade.
- Run event studies per cell (sector excess return over 1–20 days after large z-moves) and
  replace the opinion scores with measured coefficients when the sample is big enough.

## Common mistakes
- Using levels instead of changes/surprises (markets price expected moves early).
- Applying one sector sign to every company (an OMC with a big upstream arm behaves differently).
- Over-weighting macro in short-term trades. Stock-specific news dominates at the 1–10 day horizon.

## Sources
- RBI Monetary Policy Reports — sectoral transmission discussion: https://www.rbi.org.in/
- NSE Indices — sectoral index factsheets (for sector returns): https://www.niftyindices.com/
- Ministry of Petroleum (PPAC) — fuel prices and under-recoveries: https://ppac.gov.in/
- IMD — Monsoon rainfall vs long-period average: https://mausam.imd.gov.in/
- Stovall, S. *Standard & Poor's Guide to Sector Investing* (1995) — sector rotation over the cycle.
- Knowledge-base files linked above.

# Business, Credit and Capex Cycles; the External Sector (CAD, BoP, Rupee)

## Summary
Economies move in **cycles**: expansion → slowdown → contraction → recovery. Inside them run a
**credit cycle** (loan growth, then bad loans), a **capex cycle** (capacity utilisation, then
investment), an **inventory cycle** and an **earnings cycle**. Equity markets usually **lead**
the economy by 6–9 months: they bottom in the bad news and top while data still looks
good. Sector leadership rotates with the phase. India's **external sector** (current account
deficit, capital flows, forex reserves, rupee) decides how exposed it is to oil shocks and
global risk-off episodes, as in 2013 ("fragile five"), 2018 and 2022. See also
[market cycles](../06-crises-and-cycles/market-cycles.md) and
[global factors](../10-global-markets/global-factors-india.md).

## Detailed explanation

### 1. Business-cycle phases (practical classifier) **[Strategy]**
```
growth_momentum    = 3-month avg PMI composite − its 12-month avg   (or GDP/GVA y/y change over 2 quarters)
inflation_momentum = 3-month change in CPI y/y
phase:
  recovery    : growth_momentum > 0 and inflation_momentum ≤ 0   (growth up, inflation down)
  expansion   : growth_momentum > 0 and inflation_momentum > 0
  slowdown    : growth_momentum ≤ 0 and inflation_momentum > 0   (stagflation-like)
  contraction : growth_momentum ≤ 0 and inflation_momentum ≤ 0
```
| Phase | Policy usually | Leading sectors **[Opinion — historical tendencies]** | Lagging |
|---|---|---|---|
| Recovery | Easy, rates low | Banks/NBFCs, autos, realty, consumer discretionary, small caps | Defensives |
| Expansion | Neutral → tightening | Capital goods, industrials, metals, cement, IT (global upcycle) | Utilities |
| Slowdown | Tight, yields high | Energy/upstream, FMCG, pharma, healthcare, utilities | Rate-sensitives, small caps |
| Contraction | Cutting | Defensives first; then early cyclicals as the market bottoms | Metals, capital goods |

### 2. Credit cycle
```
bank_credit_growth_yoy (RBI fortnightly) ; credit_deposit_ratio = advances / deposits
credit_to_GDP_gap = credit/GDP − HP-filtered trend (BIS method, λ = 400,000 quarterly)   # > 10 pts = overheating warning
NPA cycle: GNPA ratio (RBI Financial Stability Report, June & December)
```
**[Fact — India history]**: the 2004–2011 credit and capex boom led to the "twin balance sheet"
problem (stressed corporates + stressed banks). GNPA of scheduled commercial banks peaked
~11.2% (March 2018), then the IBC (2016), recapitalisation and the AQR clean-up brought it
down to ~2.3–2.6% by FY25 **[Uncertain — check the latest FSR]**. Lesson: fast credit growth
in one segment (infra 2008–11, NBFC/real estate 2016–18, unsecured retail 2022–24) precedes
stress 2–4 years later.

### 3. Capex and inventory cycles
- **Capacity utilisation** (RBI OBICUS survey, quarterly) above ~75% tends to trigger new
  private capex **[Opinion]**. Watch order inflows of capital-goods firms and new project
  announcements (CMIE CapEx).
- Inventory cycle: rising inventory/sales with falling orders (PMI new orders − inventories
  < 0) → production cuts → earnings downgrades for cyclicals.

### 4. External sector **[Fact]**
```
current_account = trade balance (goods) + services (IT/BPO exports) + primary income + secondary income (remittances)
CAD_pct_GDP = −current_account / nominal GDP
BoP overall = current account + capital account (FDI, FPI, ECB, NRI deposits, banking) ± errors
Δ forex reserves ≈ BoP overall (ex valuation changes)
import_cover_months = forex_reserves / (annual imports / 12)
basic_balance = current account + net FDI     (stable financing)
```
India's structure: large goods deficit (oil, gold, electronics) offset by services surplus
(~US$ 150–200 bn) and remittances (~US$ 120–135 bn, the largest in the world)
**[Uncertain — latest-year figures, check RBI BoP release]**. CAD is typically 0.5–2.5% of GDP;
above ~2.5–3% has historically been a stress zone (2012–13 ~4.8%).
**Oil rule of thumb [Opinion/Uncertain]**: each US$10/bbl rise in crude widens the CAD by
~0.3–0.5% of GDP and adds ~0.2–0.4 pp to CPI over time (pass-through depends on the government's
pricing choices).

### 5. The rupee
| Driver | Effect on INR |
|---|---|
| Wider CAD (oil, gold imports) | Weaker |
| FPI outflows (risk-off, US yields up, strong dollar index DXY) | Weaker |
| FDI, index-inclusion bond inflows, remittances | Stronger |
| RBI intervention (sells/buys dollars from reserves) | Smooths volatility; reserves fall/rise |
| Inflation differential vs US | Long-run depreciation (PPP): ~2–4% a year historically **[Opinion]** |
REER (real effective exchange rate; RBI 40-currency index): > 100 and rising = rupee overvalued
in real terms → exporters' competitiveness falls.
**[Changes often]** The rupee weakened sharply in 2026 (press reports of ~97/US$ in May 2026),
then recovered to about **93.8/US$ on 12 Nov 2026** (RBI) and ~92.7 on 20 Nov 2026 (press). Forex
reserves were about **US$ 719.5 bn on 6 Nov 2026** (RBI WSS) and ~US$ 705 bn in the week to 13 Nov
2026 (press). Fetch the live RBI reference rate and WSS before using any level.

**Stock effects**: weak rupee → IT services, pharma exporters, specialty chemicals and textiles
gain (export revenue); OMCs, airlines, paint and capital-goods importers and companies with
unhedged foreign debt lose. Foreign investors' returns fall in dollar terms, which can
trigger further FPI selling.

## Formulas / examples (INR)
**Rupee effect on an IT company**: 90% of revenue in US$, EBIT margin 20%, costs 70% in INR.
Per ₹100 of revenue: costs ₹80 (₹56 in INR, ₹24 in US$). A 5% rupee depreciation → revenue
₹104.5 (US$ part 90 × 1.05 + 10), costs ₹56 + ₹25.2 = ₹81.2 → EBIT ₹23.3 vs ₹20 → **~+16%**
(margin 20.0% → 22.3%) before hedging losses and pass-through to clients. Rule of thumb used by analysts: each 1% INR depreciation adds ~25–35 bp to
EBIT margin **[Opinion]**.

**Import cover**: reserves US$ 650 bn, annual imports US$ 900 bn → 650 / 75 = **8.7 months**
(above the classic 3-month comfort level) **[illustrative figures]**.

## How to use it in trading/investing
- Phase classifier → sector tilt inputs for long-term and positional suggestions
  ([macro matrix](macro-sector-impact-matrix.md)).
- External stress flag: CAD > 2.5% of GDP, or reserves falling > 5% in 3 months, or INR down > 4%
  in 3 months → reduce small-cap/high-beta exposure; prefer exporters.
- Credit flag: system credit growth > 18% for 4+ quarters with credit growth > deposit growth
  → caution on lenders with the fastest growth.

## Common mistakes
- Using the economic data cycle to time stocks (markets lead by months).
- Treating rupee weakness as always bad for Indian stocks (exporters benefit).
- Ignoring reserves adequacy when judging how much RBI can defend the rupee.

## Sources
- RBI — Weekly Statistical Supplement (reserves, reference rate): https://rbi.org.in/scripts/WSSView.aspx?Id=28084
- Deccan Herald — forex reserves US$ 705.3 bn (week to 13 Nov 2026): https://www.deccanherald.com/india/forex-reserves-drop-142-billion-to-70534-billion-4225427
- RBI — Balance of Payments data (quarterly), Handbook of Statistics: https://www.rbi.org.in/Scripts/AnnualPublications.aspx?head=Handbook%20of%20Statistics%20on%20Indian%20Economy
- RBI — Financial Stability Report (Jun/Dec): https://www.rbi.org.in/Scripts/FsReports.aspx
- RBI — OBICUS survey (capacity utilisation): https://www.rbi.org.in/
- RBI — Weekly Statistical Supplement (forex reserves): https://www.rbi.org.in/Scripts/WSSViewDetail.aspx
- BIS — Credit-to-GDP gaps methodology: https://www.bis.org/statistics/c_gaps.htm
- Burns, A. & Mitchell, W. *Measuring Business Cycles* (NBER, 1946).
- Brecorder — rupee slide toward 97/US$ (May 2026): https://www.brecorder.com/news/amp/40410271

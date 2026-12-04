# RBI and Macro Data That Moves Markets

## Summary
The **Reserve Bank of India (RBI)** sets interest rates through its **Monetary Policy
Committee (MPC)**, manages liquidity, the rupee and bank regulation. Rate changes move
bank, NBFC, real-estate and auto stocks, bond yields and the rupee. Other key macro data:
**CPI inflation, GDP, IIP, PMI, GST collections, trade deficit, FII/DII flows, crude oil,
US Fed policy, USD-INR**. After two hikes (Oct 2026: +25 bp; **4 Dec 2026: +50 bp**) the
**repo rate is 6.00%** with a **"calibrated tightening"** stance, as inflation rose to the
top of the 2–6% band **[Changes often — check the latest MPC statement]**.

## Detailed explanation

### RBI monetary policy
- **[Fact]** MPC: 6 members (3 RBI, 3 external), meets at least 4 times a year (in practice
  6, every ~2 months). Mandate: CPI inflation target **4% ± 2%** (flexible inflation
  targeting since 2016). The target was **renewed for 1 Apr 2026 – 31 Mar 2031** by government
  gazette notification (25 Mar 2026); headline CPI remains the target measure.
- **[Fact]** Data base years changed in 2026: **CPI base 2024=100** (first release 12 Feb 2026,
  Jan 2026 inflation 2.75%; food weight cut from ~42.6% to ~36.8%) and **GDP base 2022-23**
  (released 27 Feb 2026). Year-on-year CPI in the new series is comparable only from Jan 2026;
  use the official linking factor before comparing with older data. Details:
  [growth and inflation](../13-economics-macro/growth-and-inflation.md).
- **[Fact]** Policy rates: **Repo** (main rate), **SDF** (Standing Deposit Facility,
  floor of the corridor = repo − 25 bp), **MSF** (ceiling = repo + 25 bp), Bank rate = MSF.
- **[Fact]** Other tools: **CRR** (cash reserve ratio), **SLR**, OMOs (open market operations),
  VRR/VRRR auctions, FX swaps.
- **[Fact]** Recent path (code-ready table):

| Policy date | Repo | Change | Stance |
|---|---|---|---|
| Feb 2025 | 6.25% | −25 bp | neutral |
| Apr 2025 | 6.00% | −25 bp | accommodative |
| Jun 2025 | 5.50% | −50 bp | neutral |
| Aug / Oct 2025 | 5.50% | hold | neutral |
| 5 Dec 2025 | 5.25% | −25 bp | neutral |
| Feb / Apr / Aug 2026 | 5.25% | hold | neutral |
| 7 Oct 2026 | 5.50% | **+25 bp** (first hike since Feb 2023) | calibrated tightening |
| **4 Dec 2026** | **6.00%** | **+50 bp** (unanimous) | calibrated tightening |

- **[Fact]** Oct 2026 policy: RBI expected CPI ~6.0% in Oct–Dec 2026 and FY27 real GDP growth ~7.1%.
- **[Uncertain]** Dec 2026 SDF/MSF not confirmed from the RBI release; under the ±25 bp
  corridor they would be SDF 5.75% and MSF/Bank Rate 6.25%.
- **[Fact]** Stance terms: *accommodative*, *neutral*, *withdrawal of accommodation*.

### Typical market reactions **[Opinion — tendencies, not rules]**
| Event | Usually positive for | Usually negative for |
|---|---|---|
| Rate cut / liquidity easing | Banks (NIM debate), NBFCs, real estate, autos, bond prices | Rupee (weaker) |
| Rate hike | Bank deposits, rupee | Rate-sensitive sectors, high-PE growth stocks |
| Higher crude oil | Upstream oil (ONGC, Oil India) | OMCs, paints, aviation, tyres, rupee, fiscal deficit |
| Weak rupee | IT, pharma exporters | Importers, companies with foreign debt |
| US Fed hikes / high US yields | — | FPI flows to EMs, Indian equities |

### Macro data calendar (India)
| Data | Source | Frequency / timing |
|---|---|---|
| CPI inflation | MoSPI | Monthly, ~12th |
| WPI | DPIIT | Monthly, ~14th |
| IIP | MoSPI | Monthly (with ~6-week lag) |
| GDP | MoSPI (NSO) | Quarterly, end of 2nd month after quarter |
| GST collections | Finance Ministry | Monthly, 1st |
| PMI (Manufacturing / Services) | S&P Global / HSBC | Monthly, 1st–3rd working day |
| Trade balance | Commerce Ministry | Monthly, mid-month |
| FPI flows | NSDL FPI monitor | Daily |
| FII/DII cash flows | NSE (provisional) | Daily |
| Union Budget | Finance Ministry | 1 Feb each year |
| RBI policy | RBI | ~6 times a year |

## Formulas / examples (INR)

**Real interest rate**
```
real_rate ≈ repo_rate - cpi_inflation_yoy
```
Example: repo 6.00%, CPI 6.0% → real rate ≈ 0% (Dec 2026 conditions; tightening aims to make it positive).

**Equity risk premium (earnings yield gap)**
```
earnings_yield = 1 / nifty_PE * 100
ERP = earnings_yield - 10Y_GSec_yield
```
Example: Nifty P/E 22 → EY 4.55%; 10Y G-sec 6.4% → ERP ≈ −1.85%.
**[Opinion]** A strongly negative gap is often read as expensive equities vs bonds.

**Bond price sensitivity (duration)**
```
%Δprice ≈ -modified_duration * Δyield
```

**Rupee impact on an exporter's revenue**
```
revenue_INR = revenue_USD * USDINR
```
Example: $100 m revenue, rupee 83 → 86: INR revenue rises ₹830 cr → ₹860 cr (+3.6%).

## How to use it in trading/investing
- **[Strategy]** Add a macro "regime" feature for models: rate trend, CPI trend, FII flow
  trend (20-day sum), crude trend, USD-INR trend, India VIX level.
- **[Strategy]** Reduce position size around high-impact events (RBI policy, Budget,
  election results, US Fed/CPI) — intraday volatility spikes.

## Common mistakes
- Reacting to the headline rate decision and ignoring the stance and liquidity guidance.
- Using revised macro data in backtests (look-ahead bias) — use first-release values.

## Sources
- PIB/MoSPI — New CPI series, base 2024 (Feb 2026): https://static.pib.gov.in/WriteReadData/specificdocs/documents/2026/feb/doc2026212787501.pdf
- PIB — New GDP series FAQ (base 2022-23): https://www.pib.gov.in/FaqDetails.aspx?NoteId=157582
- RBI Bulletin — on the renewed inflation target: https://www.rbi.org.in/Scripts/BS_ViewBulletin.aspx?Id=24174
- RBI — Monetary policy statements and press releases: https://www.rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx
- RBI — MPC resolution Feb 2026: https://www.website.rbi.org.in/documents/d/rbi/prmpcresolutionfeb2026
- Business Standard — RBI MPC Aug 2026 (repo unchanged): https://www.business-standard.com/finance/news/rbi-mpc-repo-rate-unchanged-neutral-stance-inflation-growth-126080500325_1.html
- Business Standard — RBI MPC Oct 2026 (repo hiked to 5.5%): https://www.business-standard.com/finance/news/rbi-mpc-october-2026-repo-rate-hike-inflation-growth-gdp-sanjay-malhotra-126100700222_1.html
- Business Standard — RBI MPC Dec 2026 (repo hiked 50 bp to 6%): https://www.business-standard.com/finance/news/rbi-mpc-december-2026-repo-rate-hike-inflation-growth-gdp-sanjay-malhotra-126120400168_1.html
- Upstox — RBI MPC Dec 2026 live updates (vote details): https://upstox.com/news/market-news/economy/rbi-mpc-meeting-live-updates-governor-sanjay-malhotra-speech-address-highlights-repo-rate-december-4-2026/liveblog-204453/
- Business Today — RBI MPC Apr 2026: https://www.businesstoday.in/latest/economy/story/rbi-mpc-2026-repo-rate-unchanged-at-525-maintains-neutral-stance-524548-2026-04-08
- MoSPI — Data releases (CPI, IIP, GDP): https://www.mospi.gov.in/
- NSDL — FPI monitor: https://www.fpi.nsdl.co.in/
- RBI — Database on Indian Economy (DBIE): https://data.rbi.org.in/

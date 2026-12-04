# Growth and Inflation — GDP, High-Frequency Indicators, CPI/WPI, and What They Mean for Stocks

## Summary
Over the long run, corporate earnings grow roughly with **nominal GDP** (real growth +
inflation). Equity returns follow earnings plus valuation changes. **GDP** (or **GVA**) shows
the level and composition of growth. **High-frequency indicators** (PMI, IIP, GST, core sector,
credit, auto sales, power demand) show the direction between GDP releases. **Inflation (CPI)**
drives RBI policy, interest rates, real incomes and company margins. In 2026 India re-based
both: **GDP to 2022-23** (released 27 Feb 2026) and **CPI to 2024=100** (12 Feb 2026). Old and
new series are not directly comparable. Latest data (as of 4 Dec 2026): **Q2 FY27 real GDP
+7.9%** (nominal +12.5%); **October 2026 CPI 6.09%** (food 8.94%), above the RBI's 6% upper band;
repo **6.00%** after two hikes. **[Changes often]**

## Detailed explanation

### 1. GDP concepts **[Fact]**
```
GDP (expenditure) = C (private consumption, PFCE) + I (gross fixed capital formation, GFCF + inventories)
                    + G (government consumption, GFCE) + (X − M)
GVA (supply side) = output − intermediate consumption, by sector (agriculture, industry, services)
GDP = GVA + product taxes − product subsidies
nominal_growth ≈ real_growth + GDP_deflator_inflation
```
| Item | India detail |
|---|---|
| Releases | MoSPI/NSO: quarterly estimates ~last working day of the 2nd month after the quarter (Q2 → 30 Nov); First Advance Estimate early January; Provisional Estimate end-May |
| Base year | 2022-23 (from 27 Feb 2026); back series (pre-FY23) due by end-2026 **[Uncertain — check MoSPI]** |
| Shares (approx.) | Private consumption ~55–60% of GDP; GFCF ~30–33%; services ~55% of GVA **[Uncertain — new series weights]** |
| FY26 growth (new series) | 7.6% |
| Q1 FY27 / Q2 FY27 | 7.8% / **7.9%**; Q2 manufacturing +9.3%, exports +15.3%, private consumption +7.1% |

### 2. High-frequency indicators (direction between GDP prints)
| Indicator | Source / timing | Reading rule |
|---|---|---|
| PMI Manufacturing / Services (HSBC India, S&P Global) | 1st–3rd working day | > 50 expansion; change matters more than level |
| IIP (Index of Industrial Production) | MoSPI, ~28th, 4-week lag | y/y growth; watch capital goods and consumer durables |
| Core sector (8 industries: coal, crude, gas, refinery, fertiliser, steel, cement, electricity) | DPIIT, ~20th | ~40% of IIP weight; leads IIP |
| GST collections | Finance Ministry, 1st of month | Nominal activity + compliance |
| Bank credit / deposit growth | RBI fortnightly | Credit cycle ([cycles](cycles-and-external-sector.md)) |
| Auto sales (SIAM, company data) | 1st of month | Rural (tractors, 2W) vs urban (PV) demand |
| Power demand, fuel consumption, e-way bills, rail freight | Monthly | Activity proxies |
| Trade data (merchandise, services) | Commerce Ministry, mid-month | Exports momentum, CAD |

### 3. Growth → earnings → stocks
```
Nifty EPS growth (long run) ≈ nominal GDP growth ± margin/profit-share cycle
corporate_profit_to_GDP = listed-company PAT / nominal GDP   (low → room for margin recovery; high → mean-reversion risk) [Opinion]
market_cap_to_GDP ("Buffett indicator") = total listed mcap / nominal GDP
```
**[Fact]** Strong GDP growth does not guarantee high stock returns: valuations at the start
matter (Ritter 2005 found no positive cross-country link between real GDP growth and equity
returns). **[Opinion]** For India, a nominal GDP slowdown is the clearest earnings-downgrade
signal for banks, consumer and cyclicals.

### 4. Inflation measures **[Fact]**
| Measure | Detail |
|---|---|
| **CPI (combined)** — RBI's target | MoSPI, ~12th of month; base **2024=100** from Jan 2026 data; 12 divisions, 162 sub-classes; food weight cut to ~36.8 from ~42.6 (old series, food items) |
| Core CPI | CPI excluding food and fuel (computed by analysts; the new series also publishes more detail) |
| WPI | DPIIT, ~14th; producer/wholesale prices; base 2011-12 **[Uncertain — revision pending]**; drives input costs for manufacturers |
| GDP deflator | Implicit; nominal GDP / real GDP |
| Target | CPI 4% ± 2% (renewed to Mar 2031) — breaches above 6% for 3 quarters = RBI "failure" report to government |

Main drivers of Indian CPI: **food** (monsoon, vegetables, pulses, edible oils, MSP hikes),
**fuel** (administered retail prices; global crude with a lag), **core** (wages, rents,
services) and the **rupee** (imported inflation).

### 5. Inflation → markets
| Inflation situation | Typical effects **[Opinion — tendencies]** |
|---|---|
| Rising above target, RBI hiking | Higher bond yields → lower P/E for long-duration growth stocks; banks' NIM may rise briefly; rate-sensitives (realty, autos, NBFCs) underperform |
| Food-led spike | Rural demand hit (FMCG volumes, 2W); RBI cautious; agri-input firms may gain |
| Input (WPI) > output (CPI) | Margin squeeze for manufacturers (paints, FMCG, auto) until price hikes pass through |
| Falling inflation, real rates high | Room for cuts → rate-sensitives and growth stocks re-rate |
| WPI > CPI gap negative (input deflation) | Margin expansion for consumer companies (e.g. FY24 raw-material deflation) |

## Formulas / examples (INR)
```
yoy_inflation_t = (CPI_t / CPI_{t−12} − 1) × 100
mom_annualised  = ((CPI_t / CPI_{t−1}) ** 12 − 1) × 100       # (seasonally adjust first if possible)
base_effect: high CPI_{t−12} → low y/y now even if prices are flat
real_GDP_growth = (real_GDP_t / real_GDP_{t−4q} − 1) × 100    # y/y, quarterly
margin_pressure_index = WPI_inputs_yoy − CPI_output_yoy        # > 0 → margins squeezed
```
Example: FMCG company. Raw materials are 50% of sales and input inflation is 8%. Output price
hike 4% → gross margin change ≈ −0.5 × 8% + 4% × (1 − 0.5) ≈ **−2.0 points** before volume
effects. That is why stocks re-price on input-cost cycles before the results show it.

## How to use it in trading/investing
- **Macro regime input** ([framework](../20-recommendation-playbooks/recommendation-framework.md)):
  inflation trend (3-month change in y/y CPI), growth trend (PMI composite 3-month average vs
  50 and its direction).
- Event days (CPI ~12th, GDP end of month, PMI 1st) belong in the
  [event calendar](../19-events/event-calendar.md). Index and bank stocks move most on
  surprises versus consensus, not on the level.
- Sector tilts: see the [macro → sector matrix](macro-sector-impact-matrix.md).

## Common mistakes
- Comparing new-series CPI or GDP with old-series history without the linking factor.
- Reading headline y/y without checking base effects.
- Assuming high GDP growth = high stock returns (valuation and earnings share matter).
- Using provisional data as final: GDP and IIP are revised, so backtests must use first-release
  (vintage) data.

## Sources
- MoSPI — CPI press release October 2026 (base 2024): https://www.mospi.gov.in/uploads/latestreleasesfiles/1794480048335-Press%20Release%20of%20CPI%20for%20October%202026%20.pdf
- PIB — New CPI series (base 2024) launch, Feb 2026: https://static.pib.gov.in/WriteReadData/specificdocs/documents/2026/feb/doc2026212787501.pdf
- PIB — FAQ on new GDP series (base 2022-23): https://www.pib.gov.in/FaqDetails.aspx?NoteId=157582
- Outlook Business — Q2 FY27 GDP 7.9% (30 Nov 2026): https://www.outlookbusiness.com/economy-and-policy/indias-q2-gdp-growth-beats-forecasts-at-79-on-manufacturing-and-services-momentum
- ThePrint — October 2026 CPI breaches 6%: https://theprint.in/economy/indias-october-retail-inflation-breaches-rbis-6-ceiling-odds-of-december-repo-rate-hike-rise/3097181/
- Ritter, J. (2005), "Economic growth and equity returns", *Pacific-Basin Finance Journal* 13(5).
- RBI Act 1934, Sec 45ZA–45ZO (inflation target, MPC): https://www.rbi.org.in/

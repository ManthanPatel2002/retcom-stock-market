# Economic Calendar — US and India Events: Schedule, What They Measure, Typical Market Impact

## Summary
This calendar ranks recurring macro and policy events by **impact on Indian markets**: **High**
(can move Nifty ≥ 1% or the rupee/bonds sharply: FOMC, US CPI, NFP, RBI MPC, Union Budget, India
CPI, GDP, elections), **Medium** (PCE, US GDP, ISM, retail sales, WPI, IIP, GST, FII flows) and
**Low** (jobless claims, PMIs, trade data, core sector). For each event it gives the **release
schedule (with IST times)**, **what it measures**, and the **typical effect** on Indian indices,
sectors, the **INR** and **G-secs**, with historical examples. Engine rules (event filter, size cuts,
event modes) are in the [event calendar](../19-events/event-calendar.md). Sector mapping is in the
[macro-sector matrix](../13-economics-macro/macro-sector-impact-matrix.md). Upcoming dates go in dated
[snapshots](snapshots/). **The surprise vs consensus matters more than the level** (as of 5 Dec 2026).

## Details

### 1. How impact is judged (code-ready)
```
surprise      = actual − consensus           (consensus from Reuters/Bloomberg polls or Investing.com)
z_surprise    = surprise / stdev(past surprises for this release)       |z| ≥ 1 = meaningful
direction for India (rule of thumb):
  US hawkish surprise (hot CPI/NFP, hike) → US yields ↑, DXY ↑ → INR ↓, FPI outflow → Nifty ↓ (IT may outperform on INR)
  India inflation hot / RBI hawkish       → G-sec yields ↑ → banks/NBFC/realty/autos ↓ ; INR ↑ slightly
  growth surprise up (GDP/IIP)            → cyclicals ↑ (capital goods, metals, banks)
impact_tier: High / Medium / Low (tables below) ; time_IST ; asset reaction window (live for MCX/INR, next open for Nifty)
```

### 2. United States (IST shown for US winter; subtract 1 hour from mid-March to early November)
| Event | Tier | Schedule | Measures | Typical effect on India | Example |
|---|---|---|---|---|---|
| **FOMC decision** (+ SEP/dots in Mar/Jun/Sep/Dec) | High | 8 meetings/yr; statement 14:00 ET → **00:30 IST**; press conference 01:00 IST | Fed funds target, guidance | Gap at the next Nifty open; hawkish → INR weaker, FPI selling, IT relatively better; dovish → metals, banks, mid-caps up | 2013 "taper tantrum" (May–Aug): INR fell from ~55 to a record ~68.8 (28 Aug 2013), 10Y G-sec ~7.1% → >9% |
| **US CPI** | High | ~10th–15th, 08:30 ET → **19:00 IST** | Consumer inflation (headline, core) | MCX gold/silver react live; next-day Nifty gap; hot CPI → yields/DXY up → INR down | 13 Sep 2022 hot CPI: S&P 500 −4.3%, Nasdaq −5.2% in a day; Asian markets incl. India fell the next morning |
| **Non-farm payrolls** (Employment Situation) | High | 1st Friday (usually), 08:30 ET → **19:00 IST** (Friday night; India reacts Monday) | Jobs, unemployment, wages | Same channel as CPI; weak jobs → recession fear + rate-cut hopes | 2 Aug 2024 weak NFP + yen carry unwind → 5 Aug 2024: Nikkei −12.4%, Nifty ≈ −2.7% |
| **PCE price index** | Medium | ~last week, 08:30 ET | Fed's preferred inflation gauge | Usually smaller than CPI (CPI known first) | — |
| **US GDP** (advance) | Medium | ~4 weeks after quarter end, 08:30 ET | Growth | Recession signals hit IT (US revenue share) | — |
| **ISM manufacturing / services** | Medium | 1st / 3rd business day, 10:00 ET → 20:30 IST | Business activity (> 50 = expansion), prices paid | Metals, global cyclicals | — |
| **Retail sales** | Medium | ~mid-month, 08:30 ET | Consumer demand | Small | — |
| **Initial jobless claims** | Low | Thursday 08:30 ET | Weekly layoffs | Small unless trend breaks | — |
| **FOMC minutes; Fed chair speeches; Jackson Hole (Aug)** | Medium | Minutes 3 weeks after; 14:00 ET | Guidance | Can reprice the rate path | 26 Aug 2022 Powell Jackson Hole: S&P −3.4% that day |
| **US Treasury auctions / refunding** | Low–Medium | Weekly; refunding quarterly | Debt supply | Long yields; global risk | — |
| **US tariff / trade announcements** | High (irregular) | Unscheduled | Trade policy | Exporters, metals, whole market | 2 Apr 2025 "Liberation Day" tariffs → 7 Apr 2025 Nifty ≈ −3.2%, Sensex ≈ −2,227 pts |
| **Big-tech earnings** (Nvidia, Apple, Microsoft…) | Medium | Quarterly, after US close | AI/tech demand | Nasdaq → Indian IT sentiment | Dec 2026 AI-capex doubts hit the Nasdaq (see [snapshot](snapshots/2026-12-05.md)) |
| **EIA inventories / OPEC+** | Medium (for energy) | Wed 10:30 ET / as announced | Oil supply/demand | OMCs, paints, aviation, upstream; INR via oil import bill | — |
| **Other central banks** (ECB, BoJ, BoE, PBoC) | Medium | Scheduled | Global liquidity | BoJ hikes → yen carry unwind risk (Aug 2024) | — |

### 3. India
| Event | Tier | Schedule (IST) | Measures | Typical effect | Example |
|---|---|---|---|---|---|
| **RBI MPC decision** | High | 6 meetings/yr (Feb, Apr, Jun, Aug, Oct, Dec); **10:00** on the last day; press conference 12:00; minutes after 14 days | Repo rate, stance, liquidity measures, CRR, growth/inflation forecasts | Rate-sensitive: banks, NBFCs, realty, autos; G-sec yields; INR. Surprises matter more than the move | 4 May 2022 off-cycle 40 bp hike: Sensex −2.3% (≈ −1,307 pts). 4 Dec 2026 +50 bp to 6.00% (vs ~25 bp expected): Sensex fell to ~82,962 intraday, then closed +0.5% led by banks (higher NIM view) |
| **Union Budget** | High | 1 Feb, ~11:00 (interim budget in election years) | Fiscal deficit, capex, taxes (STT, capital gains), sector schemes | Whole market; capex → infra/capital goods/defence; tax changes → brokers, AMCs | 1 Feb 2021 (capex push): Sensex +5% (≈ +2,315 pts). 23 Jul 2024 (STT/LTCG hikes): Nifty fell ~1.3% intraday, closed slightly lower |
| **Election results** (general/state) | High | Irregular | Policy continuity | Whole market, PSUs, infra | 4 Jun 2024 general election results: Nifty −5.9%, PSU stocks hit harder |
| **CPI inflation** (base 2024) | High | ~12th (next working day if holiday), **16:00** (after close) | Retail inflation, food, core | Next-day bonds, banks; shapes RBI expectations | Oct 2026: 6.09% → contributed to the Dec 2026 hike |
| **GDP** (quarterly, base 2022-23) | High–Medium | Last working day of Feb/May/Aug/Nov, **16:00** | Growth by sector | Cyclicals; INR; RBI path | Q2 FY27: 7.9% (released 27 Nov 2026) |
| **WPI inflation** | Medium | ~14th, 12:00 | Wholesale/input prices | Input-cost sectors (chemicals, metals, FMCG margins) | — |
| **IIP** | Medium–Low | ~28th, 16:00 | Industrial output | Capital goods, consumer durables | — |
| **GST collections** | Medium–Low | 1st of month (PIB/MoF) | Tax buoyancy, consumption | Consumption, fiscal view | — |
| **FII/DII flows** | Medium | Daily provisional ~18:00 (NSE); NSDL FPI daily/fortnightly | Net buying/selling | Large-cap direction; INR | Oct 2024 record FPI selling (≈ ₹94,000 crore in the month) coincided with a ~6% Nifty fall |
| **Results season** | High (stock-level) | Q3: mid-Jan–14 Feb; Q4: mid-Apr–30 May; Q1: mid-Jul–14 Aug; Q2: mid-Oct–14 Nov | Company earnings | Stock and sector moves; IT and banks first | [results-season playbook](../19-events/results-season-playbook.md) |
| **PMI** (HSBC/S&P Global) | Low | 1st/3rd business day, 10:30 | Manufacturing/services activity | Small | — |
| **Trade data** | Low–Medium | ~15th | Exports/imports, trade deficit | INR | — |
| **Forex reserves** | Low | Friday 17:00 (RBI WSS) | RBI intervention capacity | INR | — |
| **Auto sales** | Medium (sector) | 1st of month | Monthly volumes | Auto stocks individually | — |
| **Monsoon (IMD)** | Medium (seasonal) | Apr/May forecasts; Jun–Sep progress | Rainfall | FMCG, autos (rural), agri inputs; food inflation | — |
| **SEBI board meetings / major circulars** | Medium (sector) | Announced; circulars any time | Market rules | Brokers, exchanges, AMCs; F&O volumes | 1 Oct 2024 F&O measures → capital-market stocks fell |
| **F&O expiry** | Medium (intraday) | Nifty weekly Tuesday; monthly last Tuesday; Sensex Thursday | — | Intraday volatility, pinning | [F&O on brokers](../brokers/fno-on-brokers.md) |

### 4. Impact on Indian asset classes (summary)
| Event surprise | Nifty | Sectors up / down | INR | 10Y G-sec |
|---|---|---|---|---|
| Fed hawkish / US CPI hot | ↓ | IT, pharma (USD earners) ↑ relative / rate-sensitives, metals ↓ | ↓ | ↑ |
| Fed dovish / US data soft (not recessionary) | ↑ | Banks, metals, mid-caps ↑ | ↑ | ↓ |
| RBI hike / hawkish | ↓ usually (Dec 2026: banks ↑ on NIM view) | Realty, autos, NBFCs ↓ | ↑ | ↑ |
| RBI cut / dovish | ↑ | Banks, NBFCs, realty, autos ↑ | ↓ slightly | ↓ |
| India CPI hot | ↓ | Rate-sensitives ↓ | — | ↑ |
| Budget capex up / deficit on track | ↑ | Infra, capital goods, cement, defence ↑ | ↑ | ↓ |
| Oil spike (geopolitics) | ↓ | OMCs, paints, aviation, tyres ↓ / upstream ↑ | ↓ | ↑ |

## Flows / rules / examples (INR)
**Week with FOMC Wednesday + US CPI Thursday (US winter)**: FOMC statement 00:30 IST Thursday → Nifty
reacts at Thursday 09:15. US CPI 19:00 IST Thursday → reaction on Friday's open. A swing trader holding
₹5,00,000 of rate-sensitive stocks faces two overnight gaps. The rule in the event calendar is to cut
size or hedge before the first event ([event calendar](../19-events/event-calendar.md)).

## Relevance for Retcom
- Store each event with `tier, region, time_utc, consensus, actual, surprise_z` and feed it to the
  event filter and the regime classifier ([recommendation framework](../20-recommendation-playbooks/recommendation-framework.md)).
- Historical examples are for illustration. Effects vary with the market's positioning. Test before using them as rules.

## Sources
- Federal Reserve — FOMC calendar: https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm
- BLS — Release schedules (CPI, Employment Situation): https://www.bls.gov/schedule/
- BEA — Release schedule: https://www.bea.gov/news/schedule
- RBI — MPC schedule and statements: https://www.rbi.org.in/ ; MoSPI — Advance release calendar 2026-27: https://www.mospi.gov.in/uploads/documents/releaseCalender/1793948871564-ARC%202026-27%20updated%20till%20October%202026.pdf
- ANI — Sensex/Nifty after RBI hike (4 Dec 2026): https://aninews.in/news/business/sensex-jumps-over-400-points-nifty-nears-25700-following-rbi8217s-rate-hike20261204155031/
- Historical moves: CNBC, "Dow drops 1,200 points after hot CPI" (13 Sep 2022): https://www.cnbc.com/2022/09/12/stock-market-futures-open-to-close-news.html ; Reuters on Aug 2024 global sell-off: https://www.reuters.com/markets/ ; RBI off-cycle hike 4 May 2022 (Business Standard): https://www.business-standard.com/
- NSDL — FPI monitor (Oct 2024 outflows): https://www.fpi.nsdl.co.in/

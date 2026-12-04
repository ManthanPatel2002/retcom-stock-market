# Africa Markets: South Africa, Nigeria, Egypt, Kenya

## Summary
Africa's markets are small (except South Africa) but fast-growing, **commodity- and
currency-driven**, and often hard for foreigners to exit because of **FX shortages**.
**South Africa's JSE** (founded 1887 in the gold rush) is the continent's largest and most
developed exchange; its **FTSE/JSE All Share** crossed **100,000 in Jan 2026**, peaked near
**129,300 (2 Mar 2026)** and was **~109,500 on 3 Dec 2026** **[Changes often]**. **Nigeria's
NGX** soared after the **2023 naira float** and reforms: the All-Share crossed **200,000
(Mar 2026)**, recorded highs above **250,000 (Sep–Nov 2026)**, ~**233,000–236,000 on
3 Dec 2026** (~+50% YTD in naira). **Egypt's EGX30** rose on reforms and Gulf investment but the
**pound hit a record low beyond 56/USD (Oct 2026)**. **Kenya's NSE** (Safaricom-dominated)
was among the best performers in 2026 (NASI ~+26% YTD by late Oct). For India, Africa is a
growing **trade partner (~$100bn)**, a supplier of **crude (Nigeria, Angola), coal (South
Africa), gold, pulses and cashew**, and home to Indian companies such as **Bharti Airtel
Africa, Tata, Mahindra, Sun Pharma, Cipla**.

## Detailed explanation

### Market structure
| Item | South Africa (JSE) | Nigeria (NGX) | Egypt (EGX) | Kenya (NSE) |
|---|---|---|---|---|
| Benchmark | FTSE/JSE All Share (J203), Top 40 | NGX All-Share (ASI) | EGX30 | NASI, NSE 20 |
| Hours (local) | 09:00–17:00 SAST (UTC+2) | 10:00–14:30 WAT (UTC+1) | 10:00–14:30 (Cairo, DST since 2023) | 09:00–15:00 EAT (UTC+3) |
| Hours (IST) | **12:30–20:30** | **14:30–19:00** | ~12:30/13:30–17:00/18:00 | **11:30–17:30** |
| Currency | Rand (ZAR), free float, very liquid | Naira (NGN), unified/float since Jun 2023 | Pound (EGP), several devaluations | Shilling (KES) |
| Key names | Naspers/Prosus, mining (Anglo, Gold Fields, Sibanye), banks (FirstRand, Standard Bank), MTN | Dangote Cement, MTN Nigeria, Airtel Africa, banks (Zenith, GTCO), Seplat | CIB, Talaat Moustafa, Eastern Co, Fawry | Safaricom (~40%+ of market cap), Equity, KCB, EABL |
| MSCI/FTSE class | Emerging | Frontier (FTSE frontier status restored 2026); MSCI standalone risk | Emerging (small) | Frontier |
| Key risk | Power cuts (Eskom load-shedding), politics, rand | FX repatriation, inflation, oil output | FX shortages, debt, IMF reviews | Debt/Eurobond, taxes, protests |

### Landmark history
| Period | Event | Effect |
|---|---|---|
| 1887 | JSE founded (Witwatersrand gold) | |
| 1985 | South Africa debt standstill; sanctions | Rand crash |
| 1994 | End of apartheid; foreign re-entry | Rally |
| 2001 | Naspers buys ~46% of Tencent for ~$32m | Became one of history's best VC bets (>$100bn) |
| 2008–09 | Nigerian bank bubble burst: ASI −~70% | Bank bailouts (AMCON) |
| Nov 2016 | **Egypt floats pound**: EGP 8.9 → ~18/USD | EGX30 rallies in EGP, falls in USD |
| Dec 2017 | **Steinhoff** accounting scandal (South Africa) | −90%+ |
| 2022–24 | Egypt devaluations (Mar 2022, Jan 2023, **Mar 2024 to ~50/USD**); **UAE's $35bn Ras El-Hekma deal** (Feb 2024) + IMF $8bn | Stabilisation |
| Jun 2023 | **Nigeria unifies/floats naira** (~460 → ~750, later 1,500+/USD) | ASI boom in NGN |
| 2023 | South Africa's worst load-shedding year | Grey-listing by FATF (Feb 2023; removed Oct 2025) |
| 2026 | JSE 100k (Jan); NGX >200k–250k; EGP record low (>56, Oct); Kenya Pipeline Co listing (10 Mar 2026) | |

## Formulas / examples (INR)
```
usd_return = (1 + local_return) / (1 + local_ccy_depreciation_vs_usd) − 1
inr_return = (1 + usd_return) × (1 + USDINR_change) − 1
local_ccy_depreciation_vs_usd = new_rate / old_rate − 1     # rates in local per USD
```
Example (Nigeria 2023–24): ASI +45% in NGN while NGN goes 460 → 1,400/USD (+204% more naira per
dollar) → USD return = 1.45 / 3.04 − 1 = **−52%**. ₹10 lakh invested would be worth ~**₹4.8 lakh**
(ignoring USD/INR change). **Lesson: frontier "record highs" in local currency can be big USD losses.**
Example (Egypt 2026): EGX30 ~+20% YTD; EGP −12.6% (Nov 2025 → Nov 2026, i.e. ~+14.4% more EGP
per USD) → USD return ≈ 1.20 / 1.144 − 1 = **+4.9%** **[approximate inputs]**.

## How to use it in trading/investing
- **[Strategy]** Africa is mostly a **commodity and FX signal** for India, not an investable
  universe for a retail app: watch rand (risk-appetite gauge for EM), South African coal/gold
  output, Nigerian crude, West African cocoa (see [agricultural commodities](../11-commodities/agricultural-commodities.md)).
- Indian stocks with Africa exposure: **Bharti Airtel** (Airtel Africa stake, NGN/other FX
  translation losses), pharma exporters (Cipla, Sun, Ajanta, Strides), autos (Bajaj Auto: Africa is a
  large export market, esp. Nigeria/Egypt — sensitive to naira/pound), Tata
  Motors/Mahindra, KEC/Kalpataru (power projects).
- **[Fact]** Currency devaluation in Nigeria/Egypt has hit Bajaj Auto export volumes and
  Airtel's reported profits — a direct India linkage.

## Common mistakes
- Using local-currency index returns for frontier markets.
- Ignoring exit risk: Nigeria (2016–23) and Egypt trapped foreign funds' dividends for months.
- Treating "Africa" as one market — South Africa is EM, most others frontier with very different risks.

## Sources
- Moneyweb — Daily indicators (JSE All Share): https://www.moneyweb.co.za/tools-and-data/daily-indicators/
- African Markets — FTSE/JSE All Share hits 100,000: https://www.african-markets.com/en/stock-markets/jse/ftse-jse-all-share-index-hits-historic-100-000-points-milestone
- Wikipedia — JSE Limited: https://en.wikipedia.org/wiki/JSE_Limited
- Wikipedia — Nigerian Exchange Group: https://en.wikipedia.org/wiki/Nigerian_Exchange_Group
- Nairametrics — NGX market report (3 Dec 2026): https://nairametrics.com/2026/12/03/ngx-sheds-n34-billion-as-insurance-stocks-sink-bank-rebound-fails-to-save-market/
- FXEmpire — NGX All-Share forecast, FTSE frontier upgrade: https://www.fxempire.com/forecasts/article/ngx-all-share-index-forecast-can-the-rally-survive-the-ftse-frontier-market-upgrade-1631512
- GuruFocus — EGX30 drops 3.6% amid weakening pound (Oct 2026): https://www.gurufocus.com/news/9141402/egx30-index-drops-36-amid-weakening-egyptian-pound
- Middle East Observer — Egypt's pound hits record low (Oct 2026): https://meobserver.news/business-economix/market-updates-finance/2026/10/27/egypts-pound-hits-record-low-as-debt-selling-deepens-market-strain/
- WFP — Egypt exchange rates: https://dataviz.vam.wfp.org/the-middle-east-and-northern-africa/egypt/economic/exchange-rates
- Mansa Markets — Nairobi Securities Exchange (NASI): https://www.mansamarkets.com/kenya
- IMF — Egypt programme page: https://www.imf.org/en/Countries/EGY
- Wikipedia — Steinhoff International: https://en.wikipedia.org/wiki/Steinhoff_International
- Ministry of Commerce (India) — Export Import Data Bank: https://tradestat.commerce.gov.in/

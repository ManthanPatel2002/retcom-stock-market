# India vs US — Side-by-Side Differences, How US Moves Reach India, and What the Advisor Must Change

## Summary
The US and Indian markets share the same instruments and maths but differ in **structure** (one
national market over ~17 exchanges plus wholesalers vs two exchanges with central order books),
**limits** (no daily price bands in the US vs 2–20% bands in India), **derivatives** (American-style,
100-share options with daily expiries vs European-style lots worth ₹15–20 lakh with one weekly index
expiry per exchange), **costs** (zero commission and no STT in the US vs STT, stamp duty and GST in
India), **disclosure** (EDGAR XBRL vs exchange filings), **settlement** (both T+1; India also offers
T+0) and **time zones** (US regular session is 19:00/20:00–01:30/02:30 IST). The US leads global risk
appetite; India follows in global liquidity panics but often decouples when US weakness is
rate- or sector-specific. This file links every row to the detailed file.

## Detailed explanation

### 1. Side-by-side table
| Topic | United States | India | Details |
|---|---|---|---|
| Market size | Largest; ~60% of MSCI ACWI weight **[Changes often]** | ~3–4% of ACWI; ~15–20% of MSCI EM **[Changes often]** | [us-market](../10-global-markets/us-market.md), [global factors](../10-global-markets/global-factors-india.md) |
| Regulators | SEC (securities), FINRA (SRO for brokers), CFTC (futures), Fed (Reg T) | SEBI (securities and commodities), RBI (rates, FX, LRS) | [market structure](market-structure-and-regulation.md), [SEBI](../02-official-sources/sebi-overview.md) |
| Exchanges | ~17 stock exchanges + ~30 ATSs + wholesalers; same stock trades everywhere | NSE (dominant) and BSE; MSE small | [market structure](market-structure-and-regulation.md), [NSE/BSE](../02-official-sources/nse-bse-overview.md) |
| Best price | NBBO across venues (Reg NMS); trade-through protection | Each exchange's own book; no consolidated best price | same |
| Retail order routing | Mostly to wholesalers; **PFOF legal** | Must go to exchange; PFOF not allowed | same |
| Dark pools | Yes (ATS) | No | same |
| Clearing / custody | NSCC (DTCC), DTC street-name; OCC for options | NSE Clearing / ICCL; CDSL/NSDL demat in investor's own name | same, [infrastructure](../01-history-and-basics/market-infrastructure.md) |
| Settlement | T+1 (since May 2024) | T+1 (since Jan 2023); optional T+0 | [accounts](accounts-margin-shorting-settlement.md) |
| Investor protection | SIPC $500k ($250k cash) per customer | Exchange IPF; client funds segregation rules | same |
| Regular hours (local) | 09:30–16:00 ET | 09:15–15:30 IST | [hours](hours-holidays-calendar.md), [India hours](../02-official-sources/trading-hours-and-sessions.md) |
| Regular hours in IST | 19:00–01:30 (US summer) / 20:00–02:30 (US winter) | — | [hours](hours-holidays-calendar.md) |
| Extended hours | Pre 04:00–09:30, post 16:00–20:00 ET; overnight 21:00–04:00 ET from Dec 2026 | Pre-open 09:00–09:08, closing auction session (from 2026) | same |
| Daylight saving | Yes (Mar–Nov) → IST times shift | No | same |
| Holidays | ~10 a year + early closes | ~14–16 trading holidays a year | same |
| Market-wide breaker | S&P 500 −7% / −13% (15-min halt before 15:25 ET), −20% close | Nifty/Sensex −10% / −15% / −20% with time-based halts | [circuit breakers](circuit-breakers-and-halts.md), [India](../02-official-sources/circuit-limits-and-surveillance.md) |
| Single-stock limits | **No daily band**; LULD 5-min pauses (5%/10%/20% bands around 5-min average) | Daily price bands 2/5/10/20% for non-F&O stocks; dynamic bands for F&O stocks | same |
| Surveillance lists | SSR (Rule 201), threshold list, halts | ASM/GSM/ESM, F&O ban list | same |
| Short selling | Allowed overnight with borrow (Reg SHO, locate) | Intraday only in cash; overnight via SLB or futures | [accounts](accounts-margin-shorting-settlement.md) |
| Margin | Reg T 50% initial, 25% maintenance; $2,000 minimum; intraday margin standards replaced PDT ($25k) from 4 Jun 2026 (transition to Oct 2027) | Cash delivery fully paid; MTF; intraday leverage limited by peak-margin rules (~5× max) | same, [India margin](../02-official-sources/margin-rules.md) |
| Lot size (cash) | 1 share; fractional at brokers | 1 share | — |
| Stock options | American, physical, 100 shares | European, physical, lot ₹15–20 lakh | [options](options-us.md), [F&O rules](../02-official-sources/fo-rules.md) |
| Index options | European, cash (SPX); ETF options American (SPY) | European, cash | same |
| Expiries | Daily (SPX/SPY/QQQ), weekly, monthly (3rd Fri), LEAPS | Weekly only Nifty (Tue) and Sensex (Thu); monthly last Tue/Thu | same |
| 0DTE share | ~60–66% of SPX volume (2026) | Expiry-day trading dominates index options volume | same |
| Index futures | CME ES/NQ, ~23 h/day, quarterly | NSE monthly; GIFT Nifty ~21 h in USD | [futures](futures-flow-and-gamma.md) |
| OI data | Daily (OCC), weekly COT | Intraday OI; daily participant-wise OI (FII/DII/Pro/Client) | same |
| Transaction taxes | None; SEC fee $20.60/m on sells; FINRA TAF | STT, stamp duty, exchange + SEBI fees, GST | [costs](market-structure-and-regulation.md), [India costs](../01-history-and-basics/taxes-and-costs.md) |
| Brokerage | $0 stocks; ~$0–0.65/option contract | ₹0 delivery at some brokers; ~₹20/order intraday/F&O | same |
| Accounting | US GAAP | Ind AS (≈ IFRS) | [filings](filings-and-fundamentals.md) |
| Fiscal year | Any (often Dec) | Mostly April–March | same |
| Reporting | 10-K (60–90 days), 10-Q (40–45 days), 8-K (4 business days), XBRL | Quarterly results (45 days; 60 days for Q4), annual report, LODR Reg 30 | same |
| Guidance | Common; drives reactions | Rare (some IT companies) | same |
| Results timing | Before open / after close | Often during market hours | [technical US](technical-analysis-us.md) |
| Shareholder payouts | Buybacks dominant (1% excise tax); quarterly dividends | Dividends (taxed in holder's hands); buybacks taxed as dividends/capital gains per 2024–26 rules | same, [corporate actions](../01-history-and-basics/corporate-actions.md) |
| Insider data | Form 4 within 2 business days | SEBI PIT disclosures (2 trading days) | same |
| Institutional holdings | 13F quarterly (45 days) | Shareholding pattern quarterly; MF portfolios monthly | same |
| Promoter/founder control | Dual-class shares common in tech | Promoter holdings common; pledge data public | same |
| Delivery % data | Not available | Available daily | [technical US](technical-analysis-us.md) |
| Short-interest data | FINRA twice monthly | Not published in the same way (SLB data only) | same |
| Index weighting | Float-adjusted cap (S&P 500), price-weighted (Dow) | Float-adjusted cap (Nifty, Sensex) | [indices](indices-and-etfs.md) |
| Volatility index | VIX (Cboe), VIX futures/options | India VIX (no liquid derivatives) | same |
| Retail behaviour | Large retail options and meme-stock waves; PFOF apps | Very large retail F&O participation; SEBI restrictions after losses | [history](history-and-crashes.md) |
| Algo rules | Broker pre-trade risk controls (15c3-5); no retail-algo registration | SEBI retail-algo framework (registration, order-per-second thresholds) | [algo India](../24-algo-trading/sebi-retail-algo-framework.md) |
| Foreign investors | Open; no limits | FPI registration; sector caps | — |
| Investing abroad (residents) | No limits | LRS $250k/yr, TCS 20% above ₹10 lakh | [investing from India](investing-from-india.md) |
| Tax on long-term gains (Indian resident) | US shares: LTCG > 24 months 12.5% in India; US does not tax | Indian listed equity: LTCG > 12 months 12.5% above ₹1.25 lakh; STCG 20% | same |
| Data access | EDGAR, FRED: free APIs | NSE terms forbid automated collection; BSE/NSE XBRL filings | [free data](free-data-sources.md) |

### 2. How US moves reach India (transmission)
| Channel | Mechanism | Typical effect on India | Where to read |
|---|---|---|---|
| Overnight US close and futures | S&P 500/Nasdaq close (01:30/02:30 IST) + ES/NQ until 09:00 IST → GIFT Nifty → Nifty open | Opening gap direction; correlation of Nifty open-gap with prior S&P return ~0.3–0.5 **[Uncertain]** | [global factors](../10-global-markets/global-factors-india.md) |
| Fed and US 10Y yield | Higher US real yields + stronger dollar → FPI outflows, INR weakness | Headwind for Indian equities (2013, 2022) | [economic calendar](../news/economic-calendar.md), [monetary policy](../13-economics-macro/monetary-policy-and-rates.md) |
| Dollar (DXY) and USD/INR | Weak INR helps IT/pharma exporters, hurts importers/OMCs | Sector rotation | [currency derivatives](../07-other-instruments/currency-derivatives.md) |
| Risk appetite (VIX) | VIX spikes → global de-risking | India falls in panics (2008, 2020, Aug 2024) | [indices](indices-and-etfs.md) |
| US tech and client spending | US enterprise IT budgets, big-tech capex, Accenture results | Indian IT services | [IT sector](../15-sectors/it-services.md) |
| US sector moves | Semis → Indian EMS/semis; US banks → global financial risk; energy → ONGC/OMCs | Sector-level | [macro-sector matrix](../13-economics-macro/macro-sector-impact-matrix.md) |
| ADRs | Infosys, Wipro, HDFC Bank, ICICI Bank, Dr. Reddy's ADR moves overnight | Next-day move in Indian shares | [hours](hours-holidays-calendar.md) |
| Policy (tariffs, H-1B, drug pricing) | Trade and visa policy | IT, pharma, textiles, autos | [news impact playbook](../news/news-impact-playbook.md) |
| Rotation away from US | US-specific sell-off (valuation, sector) → money to other markets | **Decoupling**: Nov 2026 S&P −3.1% vs Nifty +12% | [history](history-and-crashes.md) |

### 3. What the advisor must change when it covers the US
1. **Calendar and time**: America/New_York sessions, DST shifts, US holidays, OPEX/quad witching,
   index-rebalance days, extended/overnight sessions.
2. **Rules data**: US rule rows (MWCB %, LULD tiers, Reg T/FINRA margin, SSR, fees) as dated data, like
   the Indian [rules data spec](../02-official-sources/rules-data-spec.md).
3. **Risk**: no price bands → gap risk at earnings and after LULD pauses; size for gaps.
4. **Costs**: zero commission + spread + SEC fee/TAF on sells + FX spread + TCS cash-flow (Indian user).
5. **Permitted products for Indian residents**: cash, long-only stocks/ETFs; no margin, shorts or
   futures under LRS (options pending legal check).
6. **Returns**: show USD and INR, after US withholding and Indian tax.
7. **Signals**: re-fit entry parameters on US data; reuse risk framework; add US features (RVOL, SSR,
   short interest, earnings dates, sector-ETF RS, VIX term structure, GEX context).
8. **Data**: EDGAR, FRED, Treasury, Cboe/OCC/FINRA/CFTC + a licensed-for-use price feed
   ([free data sources](free-data-sources.md)).
9. **Compliance**: SEBI RA/IA questions for advice on foreign securities — check with counsel before
   any public launch.

## Formulas / examples (USD and INR)
```
IST_time  = ET_time + 9:30 (US on EDT) or + 10:30 (US on EST)
INR_return = (1 + USD_return) × (USDINR_end / USDINR_start) − 1
cost_round_trip_US_pct  ≈ spread_pct + sell_fees_pct + 2 × FX_markup_pct (for INR investors)
cost_round_trip_IN_pct  ≈ brokerage + STT (0.1% buy + 0.1% sell, delivery) + stamp + exchange + GST + spread
```
Worked example (cost comparison for a long-term buy and sell of ~₹10 lakh / ~$11,100):
- US (Indian investor via LRS, 0.5% FX markup each way, 2 bp spread): ≈ 0.02% + ~0.002% fees +
  1.0% FX ≈ **1.0%** — mostly FX.
- India delivery: STT 0.2% round trip + stamp 0.015% + exchange/GST/SEBI ~0.01% + spread ~0.05% ≈
  **0.28%** (+ brokerage if any).
Lesson: for an Indian investor the US trade is cheap but the **currency conversion** dominates; trade
less often and choose a low-FX-markup route.

## How to use it in trading/investing
- **[Strategy]** Before any US-related suggestion, run this checklist: product permitted for an Indian
  resident? session time in IST right (DST)? earnings or OPEX inside the holding period? costs in INR?
- **[Strategy]** For Indian ideas, classify the latest US move: global-liquidity shock (follow) vs
  US-specific (possible decoupling) before applying the global-cue bias.

## Limitations and common mistakes
- Porting Indian rules (bands, lots, STT, expiry days) into US logic or vice versa.
- Assuming India always follows the US (2022 and Nov 2026 counter-examples).
- Comparing returns across markets without currency conversion.
- Forgetting the time-zone and DST shift when aligning US and Indian daily bars (US day t closes after
  India's day t+1 has not yet opened — align by "last US close before Indian open").

## Sources
See the linked files for primary sources. Key ones:
- SEC — What we do: https://www.sec.gov/about/what-we-do
- SEBI — About SEBI: https://www.sebi.gov.in/about-sebi.html
- NYSE — Market-wide circuit breakers FAQ: https://www.nyse.com/publicdocs/nyse/NYSE_MWCB_FAQ.pdf
- NSE — Market-wide index-based circuit breakers: https://www.nseindia.com/regulations/exchange-market-regulations-trading-market-wide-circuit-breakers
- Cboe — SPX options specifications: https://www.cboe.com/tradable_products/sp_500/spx_options/specifications/
- NSE — Equity derivatives contract specifications: https://www.nseindia.com/products-services/equity-derivatives-contract-specifications
- RBI — LRS FAQs: https://www.rbi.org.in/commonman/English/Scripts/FAQs.aspx?Id=3392
- MSCI — ACWI index factsheet: https://www.msci.com/indexes/index/892400

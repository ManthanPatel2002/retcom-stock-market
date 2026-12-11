# United States Stock Market

## Summary
The US is the world's largest equity market (roughly 60% of global market capitalisation by
MSCI ACWI weight **[Changes often]**). Main venues are the **NYSE** (founded 1792, Buttonwood
Agreement) and **Nasdaq** (1971, first electronic market), plus many alternative venues.
Benchmarks: **S&P 500**, **Dow Jones Industrial Average**, **Nasdaq-100/Composite**,
**Russell 2000**. Regulator: **SEC** (1934); derivatives: **CFTC**; broker self-regulation:
**FINRA**. Regular trading **09:30–16:00 New York time = 19:00–01:30 IST (US summer, EDT) /
20:00–02:30 IST (US winter, EST)**. The US sets global risk appetite: the Fed's rate decisions,
US 10-year yields and the S&P 500's overnight move drive India's next-day opening (see
[global factors](global-factors-india.md)).

**Deep dive (Part 10, Dec 2026):** the [`us/` folder](../us/US-PARITY-MAP.md) covers US market structure,
hours/holidays, circuit breakers, indices/ETFs, history and crashes, options, futures/gamma, filings,
technical analysis, 13 more company case studies, investing from India, free data sources and
[India vs US](../us/INDIA-VS-US.md).

## Detailed explanation

### History (last ~100 years)
| Period | Event | Market effect |
|---|---|---|
| 1920s | Roaring Twenties, margin buying | Dow ~6× 1921–1929 |
| 1929–32 | Crash and Great Depression | Dow −89% (Sept 1929 → July 1932); regained 1929 peak only in 1954 ([1929](../06-crises-and-cycles/great-depression-1929.md)) |
| 1933–34 | Securities Act, Exchange Act, SEC created; Glass–Steagall | Disclosure regime |
| 1950s–60s | Post-war boom, "Nifty Fifty" growth stocks (late 60s–early 70s) | Long bull market |
| 1973–74 | Oil shock, stagflation | S&P 500 −48% |
| 1975 | "May Day" — fixed commissions abolished | Discount brokers |
| 1982–2000 | Disinflation, falling rates, tech | Great bull market (S&P ~102 → ~1,527) |
| 19 Oct 1987 | **Black Monday**: Dow −22.6% in one day | Led to circuit breakers |
| 2000–02 | Dot-com bust | Nasdaq −78%, S&P −49% |
| 2001 | Decimalisation of prices | Tighter spreads |
| 2002 | Sarbanes–Oxley (after Enron, WorldCom) | Governance rules |
| 2007–09 | Subprime/GFC; Lehman (15 Sept 2008) | S&P −57% ([GFC](../06-crises-and-cycles/global-financial-crisis-2008.md)); Dodd–Frank (2010) |
| 6 May 2010 | Flash crash | Single-stock circuit breakers (LULD) |
| 2009–2020 | QE-driven bull market; FAANG | Longest bull market |
| Feb–Mar 2020 | COVID crash | S&P −34% in 33 days; recovered by Aug 2020 |
| 2022 | Fed hikes (0–0.25% → 4.25–4.5%) | S&P −25%, Nasdaq −35% |
| 2023–25 | AI boom ("Magnificent 7"), Nvidia | Record highs; high concentration |
| April 2025 | Tariff shock ("Liberation Day", 2 Apr 2025) | S&P fell ~19% from Feb peak, then recovered **[Fact — magnitude approx.]** |
| 28 May 2024 | Settlement moved to **T+1** | |

### Market structure and key rules
| Item | Rule **[Changes often]** |
|---|---|
| Regular hours | 09:30–16:00 ET; pre-market 04:00–09:30, after-hours 16:00–20:00 ET (broker-dependent) |
| IST conversion | EDT (2nd Sun Mar → 1st Sun Nov): 19:00–01:30 IST; EST: 20:00–02:30 IST |
| Settlement | T+1 (since 28 May 2024) |
| Market-wide circuit breakers (S&P 500) | Level 1 −7% and Level 2 −13%: 15-min halt if before 15:25 ET; Level 3 −20%: closed for the day |
| Single stocks | Limit Up–Limit Down bands (5%/10%/20% by price tier), 5-min pauses |
| Pattern day trader | Old rule (≥ 4 day trades in 5 days → $25,000 minimum) replaced by intraday margin standards from 4 Jun 2026; firms may keep the old rule until 20 Oct 2027 — see [accounts and margin](../us/accounts-margin-shorting-settlement.md) |
| Margin | Reg T 50% initial; 25% maintenance (FINRA) |
| Short selling | Allowed; Reg SHO locate rule; alternative uptick rule after 10% fall |
| Disclosure | 10-K (annual), 10-Q (quarterly), 8-K (events); 13F holdings for managers > $100m (45 days after quarter) |
| Options | Daily expiries on SPX/SPY; American-style stock options; 0DTE share of SPX volume large |
| Indian investors | LRS limit US$250,000 per year (RBI); TCS 20% above ₹10 lakh a year; US dividends taxed 25% withholding under DTAA — see [investing from India](../us/investing-from-india.md) |

### Indices
- **S&P 500**: 500 large caps, float-adjusted market cap, committee-selected (profitability rule).
- **Dow Jones Industrial Average** (1896): 30 stocks, **price-weighted**.
- **Nasdaq-100**: 100 largest non-financial Nasdaq stocks (tech-heavy); **Nasdaq Composite**: all Nasdaq stocks.
- **Russell 2000**: small caps; **VIX**: 30-day implied volatility of S&P 500 options ("fear gauge").

## Formulas / examples (INR)
```
price_weighted_index (Dow) = Σ prices / Dow_divisor
IST_open = 09:30 ET + (10:30 if EST else 09:30)       # IST = UTC+5:30; ET = UTC−5 (EST) / UTC−4 (EDT)
INR_return = (1 + USD_return) × (1 + USDINR_change) − 1
```
Example: An Indian investor buys US stocks worth $10,000 at USD-INR 84 (₹8.4 lakh). The
stock rises 10% and the rupee weakens to 88: value = $11,000 × 88 = ₹9.68 lakh → INR return
**15.2%** (10% stock + ~4.8% currency).

## How to use it in trading/investing
- **[Strategy]** Feature for Indian next-day models: S&P 500 / Nasdaq overnight return, VIX
  level/change, US 10Y yield change, DXY change.
- **[Strategy]** For long-term diversification, US index exposure via Indian international
  funds/ETFs or LRS (watch overseas fund limits).
- Earnings of US tech clients (Accenture, big banks) affect Indian IT sentiment.

## Common mistakes
- Forgetting the US daylight-saving switch when timing data.
- Ignoring currency effects on returns.
- Assuming US momentum always transfers to India (correlation varies).

## Sources
- SEC — What we do: https://www.sec.gov/about/what-we-do
- NYSE — History: https://www.nyse.com/history-of-nyse
- NYSE — Market-wide circuit breakers FAQ: https://www.nyse.com/publicdocs/nyse/NYSE_MWCB_FAQ.pdf
- SEC — T+1 settlement (2024): https://www.sec.gov/newsroom/press-releases/2023-29
- S&P Dow Jones Indices — S&P 500 methodology: https://www.spglobal.com/spdji/en/indices/equity/sp-500/
- Federal Reserve History — Stock Market Crash of 1929: https://www.federalreservehistory.org/essays/stock-market-crash-of-1929
- Federal Reserve History — Stock Market Crash of 1987: https://www.federalreservehistory.org/essays/stock-market-crash-of-1987
- RBI — Liberalised Remittance Scheme FAQs: https://www.rbi.org.in/Scripts/FAQView.aspx?Id=115

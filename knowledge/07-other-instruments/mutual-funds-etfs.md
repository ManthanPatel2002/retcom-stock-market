# Mutual Funds and ETFs

## Summary
A **mutual fund (MF)** pools money from many investors and invests it per a stated
objective; investors own **units** priced at **NAV** (net asset value), calculated once a day.
An **ETF** (exchange-traded fund) is a fund whose units trade on the exchange like shares
during market hours. Indian MFs are regulated by SEBI (Mutual Funds Regulations; new
**SEBI (Mutual Funds) Regulations, 2026** approved Dec 2025) and categorised under SEBI's 2017
scheme categorisation (36 categories). Costs are the **expense ratio**: from **1 April 2026**
SEBI splits TER into a **Base Expense Ratio (BER)** plus brokerage and statutory levies, with
lower caps. Industry AUM was about **₹73.7 lakh crore at end-FY26** (AMFI data as reported).

## Detailed explanation

### Structure
- **[Fact]** Sponsor → Trust (trustees) → **AMC** (asset management company, runs the fund) →
  custodian, RTA (CAMS/KFintech). AMFI is the industry body; distributors need NISM V-A and AMFI registration (ARN).
- **[Fact]** **Direct plans** (no distributor commission, lower TER) vs **regular plans** (commission included), since 2013.
- **[Fact]** Open-ended (buy/redeem any day at NAV) vs close-ended (fixed tenure, listed).
  **Interval funds** sit in between: purchases/redemptions are allowed only in set
  transaction windows; units are listed in between **[Changes often]**.
- **[Fact]** **Growth vs IDCW option**: growth reinvests all income (NAV keeps rising). IDCW
  ("Income Distribution cum Capital Withdrawal", the name SEBI required from April 2021
  instead of "dividend") pays out part of the NAV — it is your own capital coming back, and
  the payout is taxed at slab rate. **[Strategy]** For long-term compounding, growth is almost
  always more tax-efficient; use SWP for regular cash flow.
- **[Fact]** **SIP / STP / SWP**: Systematic Investment Plan (fixed amount in at set dates),
  Systematic Transfer Plan (move a lump sum gradually from a liquid/debt fund into equity),
  Systematic Withdrawal Plan (fixed amount out; each withdrawal is a redemption with its own
  capital gain). See [return calculations](../21-investing/return-calculations.md).

### SEBI categories (Oct 2017 circular, main ones)
| Group | Categories (examples) |
|---|---|
| Equity | Large cap (≥80% in top 100), Mid cap (≥65% in 101–250), Small cap (≥65% in 251+), Large & mid, Multi cap (≥25% each in large/mid/small), Flexi cap, Focused (≤30 stocks), Value/Contra, Dividend yield, Sectoral/Thematic, ELSS (3-year lock-in) |
| Debt | Overnight, Liquid (≤91 days), Ultra-short, Low duration, Money market, Short/Medium/Long duration, Dynamic bond, Corporate bond, Credit risk, Banking & PSU, Gilt, Floater |
| Hybrid | Conservative, Balanced/Aggressive hybrid, Dynamic asset allocation (BAF), Multi-asset, Arbitrage, Equity savings |
| Others | Index funds, ETFs, Fund of funds |
| Solution | Retirement, Children's |
- **[Fact]** SEBI also created **Specialised Investment Funds (SIF)** (2025) for ₹10 lakh+ investors, between MFs and PMS.

### Costs and loads
- **[Fact]** Expense ratio is charged daily from NAV. From 1 Apr 2026: **TER = BER + brokerage
  + regulatory levies + statutory levies (GST etc.)**; BER caps cut, e.g., index funds/ETFs to
  **0.9%** (from 1.0%), close-ended equity to 1.0% (from 1.25%); BER can be performance-linked
  (optional) **[Changes often]**.
- **[Fact]** No entry load (banned 2009). Exit load per scheme (e.g., 1% if redeemed within 1 year).
- **[Fact]** Stamp duty 0.005% on purchases (July 2020).

### ETFs
- **[Fact]** Trade on NSE/BSE at market price; **iNAV** (indicative NAV) published intraday.
  Price can trade at a **premium/discount** to iNAV when liquidity is thin or demand spikes
  (e.g., international ETFs when overseas investment limits are hit).
- **[Fact]** Market makers and authorised participants (APs) create/redeem units in large
  baskets to keep price near NAV.
- Types: index (Nifty 50, Sensex, Nifty Bank), gold, silver, liquid, Bharat Bond (debt), international.

### Taxation (individuals) **[Changes often]**
| Fund type | Holding for LTCG | Tax |
|---|---|---|
| Equity-oriented (≥65% domestic equity) | > 12 months | STCG 20%; LTCG 12.5% above ₹1.25 lakh (same as shares) |
| Specified debt funds (≤35% equity) bought on/after 1 Apr 2023 | — | Gains at slab rate regardless of holding |
| Others (gold/international/hybrid in between) | 24 months (12 for listed ETFs) | LTCG 12.5% without indexation; STCG slab | 
- **[Uncertain]** rules for gold and international funds changed in Budget 2024 — verify the current Finance Act before coding.

## Formulas / examples (INR)
```
NAV = (market_value_of_assets + cash + accrued_income − liabilities − accrued_expenses) / units_outstanding
daily_expense = NAV_assets × TER / 365
units_allotted = (amount − stamp_duty) / NAV_applicable
redemption_value = units × NAV × (1 − exit_load if within period)
ETF premium/discount % = (market_price / iNAV − 1) × 100
tracking_difference = fund_return − index_TRI_return        (annual)
tracking_error = stdev(daily_fund_ret − daily_index_ret) × √252
```
**SIP XIRR** (money-weighted return)
```
solve r: Σ_i CF_i / (1 + r)^((d_i − d_0)/365) = 0     # SIPs negative, final value positive
```
Example: SIP ₹10,000/month for 12 months; final value ₹1,30,000 → XIRR ≈ **15.6%** (monthly SIPs, ~30-day spacing).

**Cost drag over 20 years**: ₹10 lakh at 12% gross, TER 1.5% vs 0.2%:
`10L × 1.105^20 = ₹73.7 lakh` vs `10L × 1.118^20 = ₹93.1 lakh` → **₹19.4 lakh** difference.

**Rupee-cost averaging**: SIP buys more units when NAV is low; average cost = harmonic mean of NAVs.

**Portfolio overlap** (two funds holding the same stocks — false diversification)
```
overlap(A,B) = Σ_stocks min(w_A,i , w_B,i)        # weights as fractions; 0 = no overlap, 1 = identical
```
Example: two large-cap funds each 9% HDFC Bank, 8% ICICI Bank, 7% Reliance … overlap of
0.55–0.70 is common **[Opinion]**. Use monthly portfolio disclosures from AMC sites/AMFI.

## How to use it in trading/investing
- **[Strategy]** Core portfolio for most users: low-cost index funds/ETFs; satellites for active ideas.
- **[Strategy]** Compare active funds by rolling 3/5-year returns vs TRI benchmark, downside capture, consistency — not 1-year return.
- Use ETFs for tactical trades (sector/index exposure) — check liquidity and premium to iNAV.
- Debt funds: check credit quality, duration (interest-rate risk), YTM, expense ratio.

Fund selection method (rolling returns, capture ratios, scorecard): [mutual-fund selection](mutual-fund-selection.md).

## Common mistakes
- Chasing last year's top fund; choosing regular plans unknowingly.
- Buying ETFs at a big premium to iNAV.
- Assuming debt funds are risk-free (2018–20 credit events; Franklin Templeton 2020).
- Too many overlapping funds.

## Sources
- SEBI — Categorization and rationalization of MF schemes (Oct 2017): https://www.sebi.gov.in/legal/circulars/oct-2017/categorization-and-rationalization-of-mutual-fund-schemes_36199.html
- Business Standard — SEBI revamps MF expense ratio framework (Dec 2025): https://www.business-standard.com/markets/news/sebi-revamps-mf-expense-ratio-framework-125121700968_1.html
- Business Today — SEBI overhauls MF rules, TER changes: https://www.businesstoday.in/mutual-funds/story/sebi-overhauls-mutual-fund-rules-changes-made-to-ter-framework-check-details-507113-2025-12-17
- Moneylife — SEBI overhauls MF expense structure: https://moneylife.in/article/sebi-overhauls-mutual-fund-expense-structure-a-comprehensive-analysis/79159.html
- AMFI — Industry data: https://www.amfiindia.com/
- AMFI — Mutual Funds Sahi Hai: https://www.mutualfundssahihai.com/
- NSE — ETFs: https://www.nseindia.com/market-data/exchange-traded-funds-etf
- SEBI circular — Renaming dividend option as IDCW (Oct 2020, effective Apr 2021): https://www.sebi.gov.in/legal/circulars/

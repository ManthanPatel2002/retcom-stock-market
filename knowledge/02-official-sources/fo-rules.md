# F&O Regulatory Framework (2024–2025 changes and current rules)

## Summary
After studies showed ~90% of individual F&O traders lose money, SEBI tightened equity
derivatives rules in two rounds: **1 Oct 2024 circular** (contract size ₹15–20 lakh, one
weekly expiry per exchange, upfront premium, expiry-day ELM, no calendar spread benefit
on expiry, intraday position-limit monitoring) and **29 May 2025 circular** (delta-based
"future-equivalent" open interest, new MWPL and ban rules, new index position limits,
pre-open for futures). Expiry days were fixed at **Tuesday (NSE)** and **Thursday (BSE)**
from **1 Sept 2025**. Budget 2026-27 raised F&O STT from 1 Apr 2026.
**All numbers here are [Changes often].**

## Detailed explanation

### Round 1 — SEBI circular SEBI/HO/MRD/TPD-1/P/CIR/2024/132 (1 Oct 2024)
| Measure | Rule | Effective |
|---|---|---|
| Upfront premium | Option buyers' premium collected upfront | 1 Feb 2025 |
| Intraday position limit monitoring | Exchanges check index-derivative limits ≥ 4 times a day | 1 Apr 2025 |
| Contract size | Min **₹15 lakh** at introduction (lot set so value is ₹15–20 lakh); reviewed semi-annually | 20 Nov 2024 |
| Weekly expiries | Only **one benchmark index** per exchange has weekly expiry (NSE: Nifty 50; BSE: Sensex) | 20 Nov 2024 |
| Tail-risk cover | **+2% ELM** on short index options on expiry day | 20 Nov 2024 |
| Calendar spread | No cross-expiry margin benefit on the expiry day of a contract | 1 Feb 2025 |

### Round 2 — SEBI circular SEBI/HO/MRD/TPD-1/P/CIR/2025/79 (29 May 2025)
- **[Fact]** **Delta-based OI / Future Equivalent OI (FutEq)**: options OI is counted as
  `OI × delta`, not notional, for MWPL and position limits.
- **[Fact]** **New MWPL** for single stocks = **lower of 15% of free float or 65 × average
  daily delivery value** (old rule: 20% of free float). Effective 1 Oct 2025, together with
  recalibrated entity-level position limits.
- **[Fact]** **Ban period**: during ban, trading allowed only if it reduces the delta-based OI
  by day end.
- **[Fact]** **Index option position limits** (per entity): net delta-based OI ₹1,500 crore,
  gross (long or short) ₹10,000 crore; intraday monitoring.
- **[Fact]** **Pre-open session** for current-month index & stock futures (and next month in
  the last 5 days of current month) — from **6 Dec 2025** (per the circular's timeline table).
- **[Fact]** Derivatives on **non-benchmark indices** need prudential norms (e.g., at least
  **14 constituents**, weight caps) — from 3 Nov 2025.
- **[Fact]** F&O eligibility criteria for stocks revised (2024): higher median quarter-sigma
  order size, MWPL and average daily delivery value; stocks failing criteria are exited.

### Expiry days (from 1 Sept 2025)
- **[Fact]** SEBI circular SEBI/HO/MRD/MRD-TPD-1/P/CIR/2025/76 (26 May 2025) limits equity
  derivative expiries to **Tuesday or Thursday**. NSE → **Tuesday** (Nifty weekly, all monthly contracts on last
  Tuesday); BSE → **Thursday** (Sensex weekly, monthly on last Thursday).
- **[Fact]** NSE discontinued weekly Bank Nifty, Fin Nifty, Midcap Select (Nov 2024).
- **[Fact]** If expiry day is a holiday, expiry moves to the previous trading day.

### Lot sizes (snapshot; never hard-code)
| Index | Lot (from Jan 2026 expiries) | Previous |
|---|---|---|
| Nifty 50 | **65** | 75 |
| Nifty Bank | **30** | 35 |
| Nifty Financial Services | **60** | 65 |
| Nifty Midcap Select | **120** | 140 |
| Nifty Next 50 | 25 | 25 |

**[Uncertain]** effective dates reported as 28 Oct 2025 (new contracts) and 30 Dec 2025
(full rollover). Read the NSE `fo_mktlots` file daily.

### Other standing rules
- **[Fact]** Stock F&O settled by **physical delivery** (since 2018–19); index F&O cash settled.
- **[Fact]** **Freeze quantity** per order (e.g., Nifty freeze qty published by NSE).
- **[Fact]** Retail investors must accept a **risk disclosure** document showing F&O loss
  statistics on login (from 2023).
- **[Fact]** STT (from 1 Apr 2026): futures 0.05% sell side; options 0.15% of premium (sell).

## Formulas / examples (INR)

**Lot size check vs SEBI band (code-ready)**
```
contract_value = index_price * lot_size
compliant      = 15_00_000 <= contract_value <= 20_00_000   (at review)
```
Example: Nifty 25,000 × 65 = ₹16,25,000 ✔.

**Delta-based (FutEq) OI**
```
futeq_OI = Σ futures_OI + Σ (option_OI_k * delta_k)       # delta signed: calls +, puts −
```
Example: 1,000 contracts long calls delta 0.4 + 500 short puts delta −0.3 (short put adds
positive delta) → 400 + 150 = 550 futures-equivalent contracts long.

**Expiry date (NSE monthly)**
```
expiry = last Tuesday of month; while expiry in holidays: expiry -= 1 trading day
```

## How to use it in trading/investing
- Expiry-day strategies (0-DTE option selling) now need more margin; backtests before
  20 Nov 2024 are not comparable with today's rules.
- Weekly Bank Nifty data stops in Nov 2024 — strategies relying on it must be rebuilt.
- Build a "rules table" keyed by effective date so backtests use the rules in force on each day.

## Common mistakes
- Backtesting with today's lot size on old data (P&L wrong by 10–20%).
- Assuming Thursday expiry for Nifty after Aug 2025.
- Ignoring that delta-based OI changes ban-list behaviour.

## Sources
- SEBI circular (1 Oct 2024) — Measures to strengthen equity index derivatives: https://www.sebi.gov.in/legal/circulars/oct-2024/measures-to-strengthen-equity-index-derivatives-framework-for-increased-investor-protection-and-market-stability_87208.html
- SEBI circular PDF CIR/2025/79: https://www.sebi.gov.in/sebi_data/attachdocs/may-2025/1748521484014.pdf
- SEBI circular SEBI/HO/MRD/TPD-1/P/CIR/2025/79 (29 May 2025) — Measures for enhancing trading convenience and strengthening risk monitoring in equity derivatives: https://www.sebi.gov.in/legal/circulars/may-2025/measures-for-enhancing-trading-convenience-and-strengthening-risk-monitoring-in-equity-derivatives_94293.html
- Business Standard — SEBI's six measures (Oct 2024): https://www.business-standard.com/markets/news/sebi-announces-six-key-changes-to-curb-speculation-in-derivatives-trading-124100101316_1.html
- Zerodha — SEBI's new rules for index derivatives: https://zerodha.com/z-connect/business-updates/sebis-new-rules-for-index-derivatives-heres-whats-changing
- Business Standard — SEBI F&O revamp: new OI metric (May 2025): https://www.business-standard.com/markets/news/sebi-fo-revamp-new-oi-metric-position-limits-july-december-rollout-125052901798_1.html
- Business Standard — NSE/BSE expiry swap: https://www.business-standard.com/markets/news/nse-bids-adieu-to-thursday-expiry-as-dates-swap-come-into-effect-explained-125082800635_1.html
- Zerodha bulletin — Revision in lot size from 30 Dec 2025: https://zerodha.com/marketintel/bulletin/429705/revision-in-lot-size-of-index-derivative-contracts-from-december-30-2025
- SEBI F&O loss study FY25 (PDF): https://www.sebi.gov.in/sebi_data/attachdocs/jul-2025/1751900271726.pdf

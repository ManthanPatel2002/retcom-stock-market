# Return Calculations — Absolute, CAGR, XIRR/IRR, TWR vs MWR, Total, Real, Rolling, Benchmark-relative

## Summary
Every number the app shows as "return" must say **which return** it is. **Absolute return** ignores
time. **CAGR** is the steady yearly rate between two values (one investment, no cash flows in between).
**XIRR / IRR** handle many cash flows (SIPs, top-ups, withdrawals) and measure the **investor's**
experience (money-weighted). **TWR** (time-weighted) removes the effect of the investor's cash-flow
timing and measures the **strategy or fund manager**. **Total return** includes dividends;
**real return** removes inflation; **benchmark-relative** return compares with an index TRI over the
same dates. Risk-adjusted measures (Sharpe, Sortino, Calmar) are in
[strategy evaluation metrics](../17-quant/strategy-evaluation-metrics.md); rolling returns for funds
are in [mutual-fund selection](../07-other-instruments/mutual-fund-selection.md).

## Detailed explanation
| Measure | Use it for | Do not use it for |
|---|---|---|
| Absolute (simple) | Holding periods < 1 year; one trade | Comparing periods of different length |
| Annualised simple | Short trades, quoted "per year" | Compounding over years |
| CAGR | Lump sum held N years; index or stock between two dates | Portfolios with cash flows (SIP) |
| XIRR | Real investor portfolio with dated cash flows (SIP, SWP, top-ups) | Judging a fund manager (cash-flow timing distorts it) |
| IRR | Equal-period cash flows (project, bond); XIRR is IRR with actual dates | Irregular dates (use XIRR) |
| TWR | Fund/strategy performance, our model portfolios vs benchmark | Telling a user how much *they* earned |
| Price return | Chart moves | Long-term comparisons (ignores dividends) |
| Total return (TRI) | Benchmarks and long-term comparisons | — |
| Real return | Long-term planning, retirement | Short-term trading |
| Rolling return | Consistency of a fund/strategy over many start dates | — |

**[Fact]** SEBI requires mutual fund performance to be shown against the scheme's **TRI**
(total return index) benchmark, not the price index — because dividends are part of the return.

## Formulas / examples (INR)
All inputs are `Decimal` money and dates (timezone-aware). Return as a fraction; format as % at display.
```
absolute_return     = (V_end − V_start) / V_start                       # V_start > 0
annualised_simple   = absolute_return × 365 / days                      # days > 0
CAGR                = (V_end / V_start) ** (1 / years) − 1              # years = days / 365.25; V_start > 0, V_end ≥ 0
total_return        = (P_end − P_start + Σ dividends) / P_start
real_return         = (1 + nominal) / (1 + inflation) − 1               # not nominal − inflation (approx. only)
inflation_adj_CAGR  = (1 + CAGR) / (1 + avg_CPI_inflation) − 1
excess_vs_benchmark = R_portfolio − R_benchmark_TRI                     # same start and end dates
XIRR: solve r: Σ_i CF_i / (1 + r) ** ((d_i − d_0).days / 365) = 0       # outflows negative, final value positive
TWR  = Π_k (1 + r_k) − 1 ;  r_k = (V_end_k − CF_k) / V_start_k − 1     # sub-period ends at each cash flow (CF at end)
TWR_annualised = (1 + TWR) ** (365 / days) − 1
rolling_N_yr_CAGR(t) = (V_t / V_{t−N}) ** (1/N) − 1  for every date t   # report min, median, max, % of periods > benchmark
```
Edge cases: V_start ≤ 0 → undefined; XIRR has no solution if all cash flows have the same sign, and can
have several solutions if signs change more than once → use bracketed root-finding (bisection on
[−0.99, 10]) and report "not defined" rather than a wrong number; periods < 1 year → show absolute
return, not CAGR (SEBI/AMFI practice for funds).

**Examples (computed in Python, 2026-12-05):**
- CAGR: ₹1,00,000 → ₹2,50,000 in 7 years → **14.0 %** a year.
- Real return: nominal 12 %, inflation 5 % → **6.67 %** (not 7 %).
- Total return: price ₹1,000 → ₹1,100 plus ₹30 dividend → **13 %** (price return 10 %).
- XIRR: −₹1,00,000 (1 Jan 2023), −₹50,000 (1 Jul 2023), +₹20,000 withdrawal (1 Jan 2024), value
  ₹1,75,000 on 30 Jun 2025 → **XIRR ≈ 12.9 %**.
- **TWR vs MWR (why they differ):** start ₹1,00,000; year 1 +20 % → ₹1,20,000; investor adds
  ₹5,00,000; year 2 −10 % → ₹5,58,000. TWR = (1.20 × 0.90)^(1/2) − 1 = **+3.9 % a year** (the
  strategy made money). XIRR = **−6.1 % a year** (the investor lost money — most capital came in
  just before the fall). Both are correct; they answer different questions.

## How to use it in trading/investing
- **[Strategy]** Show users **XIRR** on their own holdings and **TWR vs benchmark TRI** for our model
  portfolios and strategies. Label each clearly.
- Always compare over identical dates and against TRI; state whether returns are before or after
  costs and tax.
- For trading strategies, report per-trade returns in R-multiples as well
  ([position sizing](../05-technical-analysis/risk-management-position-sizing.md)).
- Long-term goals: plan with **real** returns (e.g. equity 5–7 % real is a common planning range
  **[Opinion]**).

## Common mistakes
- CAGR on a SIP portfolio (overstates or understates; use XIRR).
- Comparing a fund's return with Nifty 50 price index instead of Nifty 50 TRI.
- Annualising a 2-month gain ("120 % annualised") — misleading for users.
- Subtracting inflation instead of dividing.
- Survivorship: averaging returns of funds/stocks that still exist.

## Sources
- SEBI circular — Benchmarking scheme performance to TRI (Jan 2018): https://www.sebi.gov.in/legal/circulars/jan-2018/benchmarking-of-scheme-s-performance-to-total-return-index_37415.html
- AMFI — Return calculation and performance disclosure norms: https://www.amfiindia.com/
- CFA Institute — GIPS standards (time-weighted returns): https://www.gipsstandards.org/
- NSE Indices — Total return indices: https://www.niftyindices.com/
- Microsoft Excel documentation — XIRR function (definition of the equation): https://support.microsoft.com/en-us/office/xirr-function-de1242ec-6477-445b-b11b-a303ad9adc9d

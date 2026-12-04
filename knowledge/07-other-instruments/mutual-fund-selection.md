# Mutual-Fund Selection — Rolling Returns, Risk-Adjusted Metrics, Capture Ratios, Costs, Style Drift

## Summary
Basics (structure, categories, TER, ETFs, taxation) are in [mutual funds and ETFs](mutual-funds-etfs.md).
This file gives a **code-ready method to pick and review funds**: decide index vs active, filter
by category and cost, score active funds on **rolling returns vs the TRI benchmark**,
**risk-adjusted returns** (Sharpe, Sortino, information ratio), **up/down capture**,
**consistency**, and **portfolio checks** (overlap, concentration, style drift, AUM size,
manager tenure). **[Fact]** S&P's SPIVA India reports show that over 10 years to June 2026 more
than 70% of active funds underperformed in every equity category covered. For large-cap
exposure, a **low-cost index fund/ETF is the default**. Active funds must clear a higher bar,
mainly in mid/small-cap and flexi-cap categories **[Opinion]**.

## Detailed explanation

### 1. Decision flow
```
goal & horizon → asset allocation ([portfolio allocation](../16-risk-and-portfolio/portfolio-allocation.md))
→ for each equity sleeve: index fund/ETF by default (large cap, Nifty 50/Next 50/Midcap 150)
→ active only if candidate passes the scorecard below for 2 consecutive reviews
→ direct plan, growth option; ≤ 4–6 funds in total (more mainly adds overlap)
```

### 2. Hard filters
| Filter | Rule |
|---|---|
| Plan | Direct plan (no distributor commission) |
| Track record | ≥ 5 years (fund) and current manager ≥ 3 years, or treat as new |
| Size | Equity AUM ≥ ₹500 cr (viability); small-cap AUM not so large that inflows are restricted |
| Cost | TER ≤ category median; index funds: TER ≤ 0.30% and tracking error ≤ 0.10–0.20% **[Strategy]** |
| Category fit | Matches SEBI category and the sleeve (no "flexi-cap" bought as a large-cap substitute) |

### 3. Scorecard metrics (monthly data, vs the category's TRI benchmark)
```
rolling_ret(k)   = CAGR over every k-year window, stepping monthly (k = 3 and 5)
pct_beat         = % of rolling windows where fund CAGR > benchmark TRI CAGR
median_excess    = median(fund − benchmark) over rolling windows
sharpe           = (ann_ret − rf) / ann_vol                rf = 91-day T-bill
sortino          = (ann_ret − rf) / downside_dev           downside_dev = sd of negative monthly returns × √12
info_ratio       = ann(active_ret) / tracking_error         active_ret = fund − benchmark (monthly)
up_capture       = mean(fund ret in benchmark-up months) / mean(benchmark ret in up months) × 100
down_capture     = same for benchmark-down months × 100    (< 100 = falls less)
max_drawdown, recovery_months
alpha, beta      = regression of fund excess return on benchmark excess return
```
Score (0–100) **[Strategy — weights are a starting point]**:
30 × percentile(pct_beat 5y) + 20 × percentile(info_ratio) + 20 × percentile(100 − down_capture)
+ 15 × percentile(sortino) + 15 × percentile(−TER), all within the SEBI category.
Shortlist: score ≥ 70 **and** pct_beat(5y) ≥ 60% **and** down_capture ≤ 100.

### 4. Portfolio checks
- **Overlap** between two funds = Σ min(weight_A,i, weight_B,i) over common stocks. Above 50%
  means the second fund adds little.
- **Concentration**: top-10 weight, sector weights vs benchmark.
- **Style drift**: track holdings-based market-cap mix (large/mid/small) and value/growth tilt
  every month. Example: a "large-cap" fund with > 20% in mid/small caps, or a big tilt change
  after a manager change.
- **Cash calls**: cash > 10% for months is a hidden market-timing bet.

### 5. Review and exit rules
```
review: every 6 months on the scorecard ; exit only if 2 consecutive reviews fail (score < 50 or
        pct_beat(3y) < 40%) or a structural trigger: manager exit + style drift, merger/category change,
        TER rise above median, AUM too large for the category
tax-aware switch: compare expected improvement vs LTCG/STCG + exit load before switching
never switch on 1-year return rankings (they mean-revert)
```

## Formulas / examples (INR)
**Cost drag**: ₹10,00,000 for 20 years at 12% gross. TER 1.50% (regular) → **₹73.7 lakh**; TER 0.75%
(direct) → **₹84.3 lakh**. The 0.75 pp difference costs ~₹10.7 lakh, about 13% of the final value.

**Capture**: benchmark up-months average +4.0%, fund +4.2% → up capture 105; benchmark down-months
average −3.0%, fund −2.7% → down capture 90. Fund gains more and loses less than the index: a good sign
if it holds across rolling windows.

**Risk-adjusted**: fund 14% return, 16% vol, 10% downside deviation, T-bill 6.5% → Sharpe 0.47,
Sortino 0.75. Compare only within the same category and period.

## How to use it in trading/investing
- Long-term users: show an index-fund default for each sleeve and explain why an active fund is
  picked (scorecard values) when one is.
- SIPs: the same scorecard applies. Do not stop SIPs in drawdowns; that is when units are cheapest.

## Common mistakes
- Choosing by star ratings or last 1-year return.
- Holding 10+ funds with heavy overlap.
- Comparing against the price index instead of the TRI (dividends ignored).
- Ignoring regular-vs-direct cost and the tax cost of switching.

## Sources
- S&P Dow Jones Indices — SPIVA India Scorecard (mid-year 2026): https://www.spglobal.com/spdji/en/documents/spiva/spiva-india-scorecard-mid-year-2026.pdf
- S&P Global — Active fund underperformance in India: https://www.spglobal.com/en/research-insights/special-reports/india-forward/reimagining-growth/active-fund-underperformance-india
- SEBI — Scheme categorisation (Oct 2017) and TER framework: links in [mutual-funds-etfs.md](mutual-funds-etfs.md)
- AMFI — Fund performance data (TRI benchmarks): https://www.amfiindia.com/research-information/other-data/mf-scheme-performance-details
- Sharpe, W. (1966), "Mutual Fund Performance", *Journal of Business* 39(1); Carhart, M. (1997), "On Persistence in Mutual Fund Performance", *Journal of Finance* 52(1).

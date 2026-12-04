# Common Principles Across Great Investors

## Summary
Despite different styles (Graham's deep value, Buffett's quality compounding, Lynch's
growth-at-reasonable-price, Jhunjhunwala's India-growth conviction, Kedia's SMILE,
R. Damani's patient concentration, Porinju's contrarian small caps), the same principles
recur: **understand the business, trust good management, buy with a margin of safety,
think long term, control emotions, size bets by conviction and risk, and accept mistakes**.
This file maps them into features for a future AI suggestion engine.

## Detailed explanation

| Principle | Graham | Buffett | Lynch | Jhunjhunwala | Kedia | R. Damani | Ramesh Damani | Porinju |
|---|---|---|---|---|---|---|---|---|
| Business quality / moat | Low emphasis | **High** | Medium | High | High | High | High | Medium |
| Management focus | Low | **High** | Medium | **High** | **High** (SMILE "L") | High | Medium | High |
| Valuation discipline | **Very high** | High | High (PEG) | Medium | Medium | High | **High** | High |
| Growth emphasis | Low | Medium | **High** | **High** | **High** | Medium | High | Medium |
| Holding period | 2–3 yrs | Decades | Years | Years (plus trading) | Years | Years | Years | 1–5 yrs |
| Concentration | Diversified | Concentrated | Very diversified | Concentrated core | Concentrated | **Concentrated** | Concentrated | Diversified small caps |
| Contrarian timing | Yes | Yes | Some | **Yes** | Some | **Yes** | **Yes** | **Yes** |
| Size of companies | Any (often small) | Large | All | Mid/large | **Small** | Mid/large | All | **Small/micro** |

**[Opinion]** All of them agree that emotional control and patience are the hardest part.

## Formulas / examples (INR)
Feature set for a "great investor" style model (code-ready list):
```
quality:     roce_5y_median, roe_5y_median, cfo_to_pat_5y, gross_margin_stdev_10y
growth:      revenue_cagr_5y, eps_cagr_5y, sector_growth_estimate
management:  promoter_holding, pledge_pct, rpt_intensity, auditor_flags, incremental_roce
valuation:   pe, pe_vs_10y_median_z, peg, ev_ebitda, fcf_yield, graham_number_gap
size/liquid: mcap, adv_20d_value
sentiment:   drawdown_from_52w_high, nifty_drawdown, fii_flow_20d, india_vix
style_score_buffett  = f(quality↑, management↑, valuation moderate)
style_score_graham   = f(valuation↑↑, balance sheet↑)
style_score_lynch    = f(growth↑, PEG↓)
style_score_kedia    = f(size small, growth↑, management↑, sector TAM↑)
```
Example: a stock with ROCE 25%, EPS CAGR 20%, P/E 30 (PEG 1.5), no pledge scores high on
Buffett/Lynch quality-growth and low on Graham.

## How to use it in trading/investing
- **[Strategy]** Offer users multiple "style lenses" rather than one opinion; show which
  principles a stock satisfies and which it fails.
- **[Strategy]** Always pair a stock idea with a risk plan (position size, stop or thesis-break
  conditions) — even long-term investors define when they are wrong.

## Common mistakes
- Mixing styles randomly (buying a deep-value cyclical and holding it "forever" like a moat stock).
- Copying portfolios instead of processes.

## Sources
- See individual profiles in this folder: [Jhunjhunwala](rakesh-jhunjhunwala.md), [Kedia](vijay-kedia.md),
  [R. Damani](radhakishan-damani.md), [Ramesh Damani](ramesh-damani.md), [Porinju](porinju-veliyath.md),
  [others](other-indian-investors.md), [Graham/Buffett/Lynch](global-greats.md)
- Berkshire Hathaway letters: https://www.berkshirehathaway.com/letters/letters.html
- Motilal Oswal Wealth Creation Study: https://www.motilaloswal.com/

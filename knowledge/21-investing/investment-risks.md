# Investment Risks — A Checklist for Every Holding and Portfolio

## Summary
Every investment carries several risks at once. **Systematic** risks (market, interest rate,
inflation, currency, political/regulatory, liquidity crises) hit everything and cannot be
diversified away. They are managed through **asset allocation** and hedging. **Unsystematic**
risks (business model, governance, concentration, valuation, credit of one issuer) are specific to
one holding and are reduced by **diversification and research**. The worst outcome is a
**permanent loss of capital** (business or governance failure), not a temporary price fall. The
engine must show the main risks with every suggestion. **[Fact]** Not investment advice.

## Detailed explanation
| Risk | Meaning | How to measure (code-ready where possible) | Mitigation **[Strategy]** |
|---|---|---|---|
| **Market (systematic)** | Whole market falls | Beta to Nifty; portfolio drawdown in past crises | Allocation, cash buffer, hedges (index puts) |
| **Company-specific** | One business disappoints | Earnings volatility, guidance misses | Diversify (≥ 10–15 stocks across sectors) |
| **Business-model risk** | Product or industry made obsolete (substitution, technology, regulation) | Five-forces review ([moat](../03-fundamental-analysis/moat.md)) | Avoid single-product, single-customer firms |
| **Governance risk** | Promoter misconduct, fraud, related-party leakage | Pledge %, RPT intensity, auditor changes ([red flags](../03-fundamental-analysis/earnings-quality-red-flags.md)) | Hard exclusion filters |
| **Valuation risk** | Good company, too high a price | P/E vs own history z-score; reverse DCF implied growth | Margin of safety; stagger entries |
| **Liquidity risk** | Cannot exit at a fair price | ADV, spread, circuit history ([liquidity](../18-market-microstructure/liquidity-spread-slippage.md)) | Position ≤ small % of ADV |
| **Concentration risk** | Too much in one stock/sector/theme | Max weight, sector weight, HHI = Σ w_i² | Caps (e.g. stock ≤ 10 %, sector ≤ 25 %) |
| **Interest-rate risk** | Rates up → bond prices and high-P/E stocks down | Bond duration; equity sensitivity to 10Y yield | Duration limits; balance growth vs value |
| **Inflation risk** | Returns lose purchasing power | Real return | Equity, gold, short-duration debt |
| **Credit / default risk** | Issuer fails to pay (bonds, NBFC deposits, debt funds) | Rating, spread over G-sec | High-grade only; diversify issuers |
| **Reinvestment risk** | Coupons/maturities reinvested at lower rates | Yield curve outlook | Ladder maturities; longer G-secs |
| **Currency risk** | INR moves change returns of foreign assets or exporters/importers | USD-INR sensitivity of earnings | Know natural hedges (IT exporters gain from weak INR) |
| **Political / policy risk** | Elections, policy shifts, windfall taxes, export bans | Event calendar; sector policy exposure | Smaller positions into elections/Budget |
| **Regulatory risk** | SEBI/RBI/sector rule changes (F&O rules, telecom tariffs, pharma USFDA) | Regulatory event log | Diversify across regulators |
| **Leverage risk** | Borrowed money (MTF, F&O) amplifies losses | Gross exposure / equity | Cap leverage; no MTF for long-term holdings |
| **Opportunity cost** | Capital stuck in a dead stock | Return vs benchmark since entry; time stop | Review thesis every quarter |
| **Permanent capital loss** | Business failure, fraud, dilution | Altman Z / Piotroski F, pledge, cash burn | Avoid weak balance sheets; small size for turnarounds |

```
HHI_concentration = Σ w_i²            # 1/N = equal weight floor; > 0.15 = concentrated  [Opinion]
effective_number_of_stocks = 1 / HHI
```
Example: 5 stocks at 40/20/20/10/10 % → HHI = 0.16 + 0.04 + 0.04 + 0.01 + 0.01 = 0.26 → behaves like
**3.8** equally weighted stocks.

## How to use it in trading/investing
- **[Strategy]** Each suggestion lists its top 3 risks from this table with the metric value, and
  the thesis-invalidation condition ([research templates](../22-equity-research/research-report-templates.md)).
- Portfolio view: show HHI, sector weights, beta, and the stress tests in
  [drawdown control](../16-risk-and-portfolio/risk-of-ruin-and-drawdown-control.md) §5.

## Common mistakes
- Confusing volatility with risk of permanent loss (a quality stock down 30 % in a crash ≠ a fraud).
- Owning 20 stocks that are all the same theme (false diversification).
- Ignoring liquidity until the exit day.

## Sources
- SEBI investor education — understanding risk: https://investor.sebi.gov.in/
- Marks, H. *The Most Important Thing* (2011) — risk as permanent loss.
- CFA Institute — Risk management in portfolio context (curriculum).
- US DOJ/FTC — Herfindahl-Hirschman Index definition: https://www.justice.gov/atr/herfindahl-hirschman-index

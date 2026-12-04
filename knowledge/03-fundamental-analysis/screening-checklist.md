# Fundamental Screening Checklist (code-ready)

## Summary
A practical, rule-based checklist that combines ratios, quality, governance and valuation
into a score. It is a **[Strategy]** template — thresholds are opinions based on common
Indian practice and the investors in section 04, not facts. Use it to **shortlist**
companies for deeper analysis, not to buy blindly.

## Detailed explanation

### Stage 1 — Hard filters (exclude if any fails)
| # | Rule | Reason |
|---|---|---|
| H1 | Market cap ≥ ₹1,000 cr (configurable) | Liquidity, data quality |
| H2 | Not in ASM/GSM/ESM, not trade-for-trade | Surveillance risk |
| H3 | Promoter pledge ≤ 10% | Forced-selling risk |
| H4 | No auditor resignation / qualified opinion in last 2 years | Governance |
| H5 | Average daily traded value (20-day) ≥ ₹5 cr | Can enter/exit |
| H6 | Positive CFO in at least 4 of last 5 years (non-financials) | Real cash earnings |

### Stage 2 — Quality score (0–10)
| Rule | Points |
|---|---|
| 5-yr median ROCE ≥ 15% (banks: ROA ≥ 1%) | 2 |
| D/E ≤ 0.5 (non-financials) | 1 |
| Interest coverage ≥ 5 | 1 |
| 5-yr revenue CAGR ≥ 10% | 1 |
| 5-yr PAT CAGR ≥ 12% | 1 |
| Σ CFO / Σ PAT (5y) ≥ 0.8 | 2 |
| Promoter holding stable or rising over 4 quarters | 1 |
| Receivable days not up > 20% over 3y | 1 |

### Stage 3 — Valuation score (0–5)
| Rule | Points |
|---|---|
| P/E below own 10-yr median | 1 |
| PEG ≤ 1.5 | 1 |
| EV/EBITDA below sector median | 1 |
| FCF yield ≥ 3% | 1 |
| Price below DCF base-case value with ≥ 20% margin of safety | 1 |

### Stage 4 — Momentum/timing (optional, links to technicals)
- Price above 200-day SMA; 6-month relative strength vs Nifty > 0.
  See [moving averages](../05-technical-analysis/indicators-moving-averages.md).

## Formulas / examples (INR)
```
final_score = 0.6 * quality_score/10 + 0.4 * valuation_score/5         # 0..1
rank = sort by final_score desc, tie-break by 6m relative strength
```
Example: Quality 8/10, valuation 3/5 → 0.6×0.8 + 0.4×0.6 = **0.72**.

```python
# pseudocode — inputs are Decimal; None means data missing → rule fails safely
def roce_ok(roce_5y: list[Decimal]) -> bool:
    return len(roce_5y) == 5 and median(roce_5y) >= Decimal("15")
```

## How to use it in trading/investing
- Run monthly and after each results season; output a watchlist.
- Combine with technical entry rules for timing; with position sizing rules for risk.
- Store every input with its **as-of date** to avoid look-ahead bias in backtests.

## Common mistakes
- Treating thresholds as universal across sectors (banks, cyclicals, new-age).
- Not handling missing/negative values (PEG with negative growth, P/E with losses).
- Over-fitting thresholds to past winners.

## Sources
- Derived from: [key ratios](key-ratios.md), [valuation methods](valuation-methods.md),
  [management quality](management-quality.md), [moat](moat.md)
- Graham, B. *The Intelligent Investor* — defensive investor criteria (Ch. 14)
- Lynch, P. *One Up on Wall Street* (1989) — PEG and company categories
- Screener.in — screening query guide: https://www.screener.in/
- NSE — Surveillance measures: https://www.nseindia.com/regulations/surveillance-measures

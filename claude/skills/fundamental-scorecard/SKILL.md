---
name: fundamental-scorecard
description: Score a company on quality, growth, valuation, balance sheet and governance red flags from filed data.
user-invocable: false
---

# fundamental-scorecard

## Knowledge (read only the needed sections; cite file#section in `knowledge_used`)
- `stock-market/knowledge/03-fundamental-analysis/key-ratios.md`
- `stock-market/knowledge/03-fundamental-analysis/valuation-methods.md`
- `stock-market/knowledge/03-fundamental-analysis/earnings-quality-red-flags.md`
- `stock-market/knowledge/20-recommendation-playbooks/long-term-investing-playbook.md`

## Procedure
1. `stock-market/bin/advisor fundamentals --symbols ...` → ratios with period and filing date.
2. Score 0–5 on each pillar: quality (ROCE, margins), growth (3-year sales/EPS CAGR), valuation (P/E and EV/EBITDA vs 5-year median and peers), balance sheet (D/E, interest cover), cash conversion (CFO/PAT).
3. Red flags: pledge > 25% or rising, auditor qualification, large related-party transactions, CFO/PAT < 0.5 for 3 years. Any red flag = drop for long-term.
4. Use the sector KPIs from `15-sectors/`.

Data rule: every number comes from a CLI output with a `snapshot_id`. If data is missing or stale, say so and lower confidence or skip.

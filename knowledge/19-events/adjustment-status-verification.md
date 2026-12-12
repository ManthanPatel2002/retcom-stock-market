---
id: market.events.adjustment-status-verification
title: Corporate-Action Adjustment Methodology — Raw vs Adjusted Status, Verification, Vintage Comparison
domain: market-data
subdomain: events
topics: [corporate-actions, price-adjustment, split, bonus, dividend, total-return, data-quality]
markets: [india]
asset_classes: [equity]
tech_stack: [python, polars]
doc_type: how-to
sources: []
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-12-12
version: 1.0.0
license: internal
reliability: medium
status: draft
agents: [coding-agents]
related: [corporate-action-adjustments.md, ../23-financial-data/historical-market-data-engineering.md, ../01-history-and-basics/corporate-actions.md]
tags: [raw, split-adjusted, dividend-adjusted, total-return, vendor-adjusted, unknown, reconciliation]
---
# Corporate-Action Adjustment Methodology — Raw vs Adjusted Status, Verification, Vintage Comparison

## Summary
A price series is one of: **raw** (as traded), **split-adjusted** (splits and bonuses back-
adjusted), **split-and-dividend-adjusted**, **total-return** (dividends reinvested),
**vendor-adjusted** (adjusted by the vendor by an unknown method) or **unknown**. A series may
be called adjusted only after it was checked against dated corporate-action records; otherwise
it is "unknown". The factors are in [corporate-action adjustments](corporate-action-adjustments.md)
(**[Fact]**: bonus a:b → price factor b/(a+b); split face value x→y → factor y/x).

## Detailed explanation
1. **Test each action on its ex-date.** Close-to-close move on the first session on/after the
   ex-date: if it matches the price factor (within a tolerance, for example 3%) the series is raw
   at that action; if the move is near zero (for example within 5%) it is adjusted at that
   action; otherwise inconclusive.
2. **Combine:** all tested actions raw → raw; all adjusted and no unexplained jumps →
   split-adjusted; a mix → partly adjusted (a vendor problem); nothing testable → unknown.
3. **Unexplained jumps:** a large overnight move far from any known action suggests a missing
   record or bad data: report, never auto-adjust.
4. **Compare two downloads (vintages).** Divide one series by the other day by day: a constant
   ratio over an old block = re-adjusted between downloads; ratios differing on a few isolated
   days = bad or provisional bars (for example a bar stored mid-session); mostly different =
   different instrument or basis.
5. **Never adjust with unverified events.** Adjustments need dated records from an official
   source (exchange corporate-action files, filed manually; the NSE website forbids automated
   collection).

## Formulas / examples (INR)
- 1:1 bonus: factor 1/2. Close ₹1,000 before, ₹500 after on the ex-date → raw at the action.
- Vintage check 2026-12-12 (51 symbols, store vs a second download): 30 identical, 21 differ
  only on 2026-12-07 (part-day bars) → "differs on few days", not a re-adjustment.

## How to use it
- `python -m retcom_market.md adjustment --actions <corp_actions.csv> --cache <file> --out r.json`.
- Store the status per series in the dataset manifest; record "unknown" until verified.

## Common mistakes
- Assuming vendor data is adjusted (or raw) without testing.
- Back-adjusting dividends for a strategy that trades price levels (stops at absolute prices).

## Sources
- Internal: [corporate-action adjustments](corporate-action-adjustments.md); `md/adjustment.py`.

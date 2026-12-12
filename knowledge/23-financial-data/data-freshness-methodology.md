---
id: market.financial-data.data-freshness-methodology
title: Data Freshness Methodology — Metric-Specific Age Limits, Provisional Data, Scheduled vs Filed Dates
domain: market-data
subdomain: financial-data
topics: [freshness, staleness, fundamentals, provisional-data, data-quality]
markets: [india]
asset_classes: [equity]
tech_stack: [python]
doc_type: concept
sources: []
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-06-12
version: 1.0.0
license: internal
reliability: medium
status: draft
agents: [fundamental-trader, coding-agents]
related: [point-in-time-data.md, historical-market-data-engineering.md, ../02-official-sources/listing-disclosure-deadlines.md]
tags: [max-age, stale, per-category, unfinished-bar, scheduled-date]
---
# Data Freshness Methodology — Metric-Specific Age Limits, Provisional Data, Scheduled vs Filed Dates

## Summary
"Fresh enough" depends on the metric: a price is stale in minutes, a quarterly revenue in
months, an annual balance sheet in more than a year. Use a per-category age limit tied to how
often the data is published, report staleness instead of silently dropping, and never treat
provisional data (a forming bar, a scheduled date) as final. **[Strategy]**.

## Detailed explanation
1. **Per-category limits.** Set each limit from the publication cycle plus the filing
   deadline plus a grace period ([deadlines](../02-official-sources/listing-disclosure-deadlines.md)).
   Annual data: about 365 + 60 days + grace; quarterly: 90 + 45 days + grace. A single global
   cutoff (for example 550 days) mixes these and either keeps stale prices of quarterly data or
   drops valid annual data. The platform keeps the 550-day cutoff **off** by default and reports
   per-category staleness (`fundamentals/freshness.py`, `strategies fundamentals-audit`).
2. **Diagnose before you enforce.** Count, per date, how many symbols each policy would drop;
   only then decide (a policy change changes backtest results: it is a strategy change).
3. **Provisional data.** A daily bar before the session closes, a minute bar still forming, a
   vendor's *scheduled* results date: all are provisional. Store them only with a flag, or not
   at all.
4. **Staleness is a state, not a zero.** A stale or missing value is `None` with a reason;
   never 0.

## Formulas / examples
- `age_days(row, d) = d - available_at(row)`; `stale = age_days > limit[category]`.
- A row with `filed_on` after today (seen: IRFC FY2026 with 2027-01-19) is a scheduled date:
  warn, do not block, and do not use it before that date.

## How to use it
- Freshness audits are read-only; enabling an age limit for backtests is a recorded,
  versioned choice in the manifest (`fundamentals_max_age_days`).

## Common mistakes
- One cutoff for all metrics.
- Reading "missing" as zero.
- Storing a mid-session daily bar as final.

## Sources
- Internal: `fundamentals/freshness.py`, docs/FUNDAMENTALS.md, docs/HISTORICAL_DATA_QUALITY.md.

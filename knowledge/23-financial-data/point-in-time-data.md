---
id: market.financial-data.point-in-time-data
title: Point-in-Time Data — Available-At, As-Of Joins, Vintages and Membership Intervals
domain: market-data
subdomain: financial-data
topics: [point-in-time, look-ahead-bias, vintages, as-of-join, universe-membership]
markets: [india, global]
asset_classes: [equity, derivatives]
tech_stack: [python, polars, postgresql]
doc_type: concept
sources: []
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-12-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents, fundamental-trader, technical-trader]
related: [data-engineering.md, ../17-quant/survivorship-bias.md, historical-market-data-engineering.md, ../02-official-sources/listing-disclosure-deadlines.md]
tags: [available_at, filed_on, valid_from, valid_to, restatement, as-of]
---
# Point-in-Time Data — Available-At, As-Of Joins, Vintages and Membership Intervals

## Summary
A point-in-time (PIT) dataset answers "what did we know at time *t*?", not "what is true about
*t* today?". Every row carries the time it became available (`available_at`), corrections are
new vintages (never edits), and every lookup is an **as-of join**: the latest row with
`available_at <= t`. Without this, backtests use the future (look-ahead bias).
**[Fact]** (definition; see [data engineering](data-engineering.md) §4–5).

## Detailed explanation
1. **Three times per fact.** Event time (period end, trade date), availability time (filing,
   publication, download), and processing time (when *we* stored it). Only availability time
   may gate a decision.
2. **Vintages.** A restated result or a revised bar is a new row with its own `available_at`
   and the old row stays. A backtest dated before the revision sees the old value.
3. **As-of join.** `row = max(rows where available_at <= t, by available_at)`; optionally
   refuse a row older than a metric-specific age ([freshness](data-freshness-methodology.md)).
4. **Membership intervals.** Index or F&O membership is `[valid_from, valid_to)` per
   instrument; a stock is in the universe on day *d* only inside an interval
   ([survivorship](../17-quant/survivorship-bias.md)).
5. **Decision timing.** A daily decision after the close may use that day's bar; an
   intraday decision at 09:30 may use only bars that closed by 09:30.

## Formulas / examples (INR)
- Results filed 25 Apr 2024 (time unknown): `available_at = 26 Apr 2024` (next day). A swing
  decision on 25 Apr must not see it; on 26 Apr it may.
- Membership: ABC in the universe 1 Jan–1 Mar 2024 (`valid_to` exclusive): on 1 Mar 2024 ABC is
  not offered.

## How to use it
- In this platform: fundamentals use `filed_on` (usable-from date) via
  `fundamentals/pit.as_of`; universes use `strategies/universe.py` (`universe-history.v1`);
  bars are pinned by dataset snapshots (`md/registry.py`).
- Record in every backtest manifest which inputs were point-in-time and which were not.

## Common mistakes
- Gating on period end instead of filing date.
- Overwriting a corrected value (the old backtest can no longer be repeated).
- Using today's constituents for past dates.
- Off-by-one: a usable-from date already includes the one-day delay; adding another delay
  trades one session late (the Milestone E `fund_results_day` fix).

## Sources
- Internal: [data engineering](data-engineering.md) §4–5, [ML for markets](../25-ai-ml/ml-for-markets.md) §2.
- Concept is standard practice; no regulatory source needed.

---
id: market.quant.survivorship-bias
title: Survivorship Bias — Why Today's Universe Lies About the Past, and How to Fix or Disclose It
domain: market-data
subdomain: quant
topics: [survivorship-bias, universe, point-in-time, backtesting]
markets: [india, global]
asset_classes: [equity, derivatives]
tech_stack: [python]
doc_type: concept
sources: []
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-12-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents, technical-trader, fundamental-trader]
related: [robustness-testing.md, backtest-bias-and-realistic-execution.md, ../23-financial-data/point-in-time-data.md, ../14-derivatives/historical-fo-universe-methodology.md]
tags: [delisted, index-membership, fo-list, coverage, disclosure]
---
# Survivorship Bias — Why Today's Universe Lies About the Past, and How to Fix or Disclose It

## Summary
A backtest that picks stocks from today's list (today's index, today's F&O stocks) only tests
companies that survived and grew enough to be on that list. Failures, delistings and stocks that
dropped out are missing, so returns look better than they were. **[Fact]** (definition). The
fix is a point-in-time universe; when it is not available, the result must say it is biased and
for how much of the window.

## Detailed explanation
1. **Sources of the bias:** delisted and merged companies; stocks removed from an index or
   from F&O after falling; symbol changes that break history.
2. **Point-in-time universe:** membership intervals per instrument with the dates it entered
   and left ([PIT data](../23-financial-data/point-in-time-data.md)). On each day the strategy may
   only consider members of that day; trades already open are still managed to exit.
3. **Coverage disclosure:** when the history covers only part of the window, count the days
   that fell back to a static list. The platform's manifest field
   `universe.point_in_time.days_static_fallback` does this, and the run is marked
   `survivorship_biased` when it is above zero.
4. **Direction of the error:** usually optimistic (losers missing), but for short or
   mean-reversion strategies it can go either way: do not "correct" by a fixed haircut.

## Formulas / examples
- Window 1,000 sessions, history covers 700: `days_static_fallback = 300` → biased (30%).

## How to use it
- Supply a universe file built from official exchange lists (`strategies universe import-csv`)
  or from `hist.index_membership` snapshots; never invent membership.
- Read every result that says `survivorship_biased: true` as an upper bound.

## Common mistakes
- Using a current constituent file for a 10-year test.
- Dropping a stock from the data on the day it left the universe while it had an open trade.

## Sources
- Internal: [data engineering](../23-financial-data/data-engineering.md) §4; docs/BACKTEST_BIAS_AUDIT.md.

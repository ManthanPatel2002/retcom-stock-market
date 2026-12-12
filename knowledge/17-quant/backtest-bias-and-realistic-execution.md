---
id: market.quant.backtest-bias-and-realistic-execution
title: Backtest Bias and Realistic Execution — Look-Ahead, Fill Assumptions, Volume Participation, Costs
domain: market-data
subdomain: quant
topics: [backtesting, look-ahead-bias, execution, liquidity, participation-rate, transaction-costs]
markets: [india]
asset_classes: [equity, derivatives]
tech_stack: [python]
doc_type: concept
sources: []
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-12-12
version: 1.0.0
license: internal
reliability: medium
status: draft
agents: [coding-agents, technical-trader, fundamental-trader, option-trader]
related: [robustness-testing.md, survivorship-bias.md, ../18-market-microstructure/liquidity-spread-slippage.md, ../24-algo-trading/execution-and-backtest-infrastructure.md]
tags: [volume-cap, partial-fill, zero-volume, forced-exit, r-multiple, sensitivity]
---
# Backtest Bias and Realistic Execution — Look-Ahead, Fill Assumptions, Volume Participation, Costs

## Summary
Most backtests are too optimistic in the same few ways: they use information before it was
available, they assume every order fills completely at the touched price, they ignore how much
volume the market actually traded, and they under-count costs. Each assumption should be
explicit, recorded in the run's manifest, and tested by a sensitivity run. **[Strategy]**.

## Detailed explanation
1. **Look-ahead:** see [PIT data](../23-financial-data/point-in-time-data.md). Typical bugs: using
   the close of the signal day for an entry at that day's open; off-by-one filing dates.
2. **Fill model:** stop orders fill at the trigger or a gap open plus adverse slippage; limits
   fill only when traded through; stop first when both are touched in one bar (conservative).
3. **Volume participation:** `participation = order_qty / bar_volume`. Rule of thumb: ≤ 1% of
   daily volume for a one-shot order, ≤ 5–10% when worked over the day **[Strategy]**
   ([liquidity](../18-market-microstructure/liquidity-spread-slippage.md)). A cap limits each bar's
   fill; the rest waits for later bars (exits) or is cancelled/rejected (entries). A zero-volume
   bar fills nothing. Forced exits (square-off, time stop, invalidation) are taken in full but
   counted as over-cap.
4. **R vs rupees:** R-multiples are size-independent. Capping the filled quantity changes
   rupee P&L and capacity but barely changes R, unless exits spread over several bars at worse
   prices. Size positions in rupees when testing capacity.
5. **Unknown volume:** synthetic option prices on an index path have no option volume; a cap
   must reject those trades or mark them "volume unknown", never pretend.
6. **Costs:** use dated cost schedules (brokerage, STT, exchange, SEBI, stamp, GST) for the
   trade date; never change historical costs without an authoritative source.

## Formulas / examples (INR)
- ₹1 crore at ₹110 ≈ 90,900 shares; bar volume 100,000; a 1% cap allows 1,000 shares.
- Real-data check (2026-12-12, 51 stocks, 2020-07..2024-11, `tech_52wk_breakout`, ₹1 crore per
  trade): no cap / 10% / 5% identical; 1%: 2 entries and 1 exit capped, net P&L −₹19.6 lakh →
  −₹26.3 lakh, expectancy unchanged (−0.068R); 0.1%: 20 entries capped, expectancy −0.057R.

## How to use it
- `strategies backtest --max-participation 0.05 --position-value 1000000` and
  `--liquidity-sensitivity` (compares no cap, 10%, 5%, 1%); the default stays the legacy model so
  old results remain comparable.

## Common mistakes
- Fixed tiny test sizes that make every liquidity check pass.
- Applying a cap to forced exits (hides the risk of being stuck) or ignoring it silently.

## Sources
- Internal: [liquidity](../18-market-microstructure/liquidity-spread-slippage.md),
  [execution infrastructure](../24-algo-trading/execution-and-backtest-infrastructure.md);
  `advisor/paper.LiquidityCap`; docs/EXECUTION_REALISM.md.

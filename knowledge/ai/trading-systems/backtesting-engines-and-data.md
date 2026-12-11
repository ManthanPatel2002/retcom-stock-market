---
id: ai.trading-systems.backtesting-engines-and-data
title: Backtesting Engines and Backtest Data — Vectorised vs Event-driven, Library Choices, Point-in-time Data and ML-model Backtests
domain: trading-systems
subdomain: trading-systems
topics: [backtesting-engines, vectorized-backtesting, event-driven-backtesting, point-in-time-data, survivorship-bias, corporate-actions, ml-backtesting, signal-to-order]
markets: [IN, US]
asset_classes: [equity, futures, options]
tech_stack: [polars, numpy, vectorbt, backtrader, postgresql]
doc_type: comparison
sources: [lib-vectorbt, lib-backtrader, lib-polars, book-afml, paper-harvey-liu-zhu-2016, paper-dsr-2014]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-06-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents, performance-reviewer]
related: [execution-costs-paper-and-live-safety.md, robustness-walk-forward-stress-monte-carlo.md, ../machine-learning/validation-and-leakage.md, ../../05-technical-analysis/evidence-and-backtesting.md, ../../24-algo-trading/execution-and-backtest-infrastructure.md, ../../19-events/corporate-action-adjustments.md]
tags: [vectorbt, backtrader, own-engine, bar-close, next-open, lookahead, survivorship, index-membership, delisted, adjusted-prices, predictions-table, gates]
---

# Backtesting Engines and Backtest Data

## Summary
A backtest simulates what a strategy **would have done with only the information available at each moment, after all
costs**. The biases and the backtest specification checklist are already in
`../../05-technical-analysis/evidence-and-backtesting.md`; engine components are in
`../../24-algo-trading/execution-and-backtest-infrastructure.md`. This doc adds: how to choose an engine, why Retcom
uses its **own engine** (`advisor/backtest.py`, `agents/backtest.py`, `backtest/walkforward.py`, `sim/*`), the
point-in-time data rules, and how to backtest **ML models** (predictions stored per fold, not refit on all data).

## Engine types
| Type | How | Pros | Cons | Use |
|---|---|---|---|---|
| **Vectorised** | Signals and returns as arrays/columns; positions shifted one bar | Very fast; easy parameter sweeps | Hard to model path-dependent logic (stops intrabar, partial fills, margin) | Research screens, factor tests |
| **Event-driven** | Loop over events (bars/ticks); strategy reacts; broker simulator fills orders | Realistic order logic, margin, costs; same code shape as live | Slower; more code | Final validation, options, intraday |
| **Hybrid** | Vectorised signal generation + event-driven execution simulation | Speed + realism | Two code paths to keep consistent | Retcom's pattern **[Strategy]** |

## Library choices (versions/licences checked 2026-12-12)
| Library | Licence | Status | Notes |
|---|---|---|---|
| **vectorbt** 1.2.2 | Apache-2.0 **with Commons Clause** (restricts selling the software) | Active | Fast vectorised research; check licence terms before any commercial use. |
| **Backtrader** 1.9.78.123 | GPLv3 | **Last release 2023-04** (unmaintained) | Event-driven, mature API; GPL obligations if distributed; ageing dependencies. |
| Own engine (Retcom) | Internal | Active | Indian charges (`sim/charges.py`), fills (`sim/fills.py`), margin (`sim/margin.py`), settlement, option payoff/pricing — **use and extend this** |
Recommendation: keep the in-house engine as the **source of truth** for gates; external libraries only for exploratory
research, never for promotion decisions **[Strategy]**.

## Point-in-time (PIT) data rules
1. **Universe as of the date:** include stocks that later delisted/merged; index membership by effective date. Retcom
   gap: no PIT index membership yet (Gate 1 not met) → results on today's constituents are survivorship-biased and
   must say so.
2. **Prices:** decisions on raw/unadjusted prices as traded; returns on adjusted series
   (`../../19-events/corporate-action-adjustments.md`); keep both.
3. **Fundamentals:** usable from `filed_on` (plus a delay), not `period_end`; restated values only from the restatement date.
4. **News/events:** usable from `first_seen` timestamp; no news archive before 2026-12 → news strategies cannot be
   backtested before then (known gap).
5. **Rules/charges:** costs and lot sizes as of the trade date (charges dated only from 2020-07 → develop split starts
   2020-07-01).
6. **Bar timing:** a signal computed on the close of bar t trades at the open of t+1 (or a modelled close auction
   fill), never at the close of t that produced it.

## Backtesting ML models
- Use the walk-forward / purged splits (`../machine-learning/validation-and-leakage.md`); for each fold, train on past
  data only and **write predictions** to a table `(model_version, fold, symbol, ts, score)`.
- The trading backtest reads only these out-of-fold predictions → the trading simulator never sees a model trained on
  future data.
- Thresholds/position rules fixed on the develop split; validate split for selection; **holdout read once per strategy
  family** (`gates.toml`).
- Count every model/threshold variant tried (deflated Sharpe ratio, `paper-dsr-2014`; multiple-testing context,
  `paper-harvey-liu-zhu-2016`).

## Python: next-bar execution guard (vectorised)
```python
import polars as pl


def positions_from_signals(df: pl.DataFrame) -> pl.DataFrame:
    """df: symbol, ts (sorted), signal ∈ {-1,0,1} computed at bar close. Position applies from the NEXT bar."""
    return df.sort(["symbol", "ts"]).with_columns(
        pl.col("signal").shift(1).over("symbol").fill_null(0).alias("position")
    )
```
A unit test should assert that shifting signals backwards (peeking) changes results — a cheap leakage canary.

## Failure modes
Using today's index constituents; same-bar execution; adjusted prices for stop levels; fundamentals at period end;
refitting the model on all data then backtesting; external engine results used for promotion; forgetting costs for
small-cap illiquidity.

## References
vectorbt and Backtrader PyPI metadata (2026-12-12), Polars, `book-afml`, `paper-dsr-2014`, `paper-harvey-liu-zhu-2016`.

## Related
[Costs, paper & live safety](execution-costs-paper-and-live-safety.md) · [Robustness](robustness-walk-forward-stress-monte-carlo.md) · [Validation & leakage](../machine-learning/validation-and-leakage.md) ·
[Evidence & backtesting](../../05-technical-analysis/evidence-and-backtesting.md) · [Execution & backtest infrastructure](../../24-algo-trading/execution-and-backtest-infrastructure.md) · [Corporate actions](../../19-events/corporate-action-adjustments.md)

# Algo System Design — Signal → Risk → Execution, Execution Algorithms, Backtest Engines, Live Safeguards

## Summary
An automated trading system has the same parts whether it trades for one user or many:
**data ingestion → signal generation → risk checks → order management (OMS) → broker/exchange →
fills → position and P&L tracking → reconciliation → monitoring and audit**. **Execution algorithms**
(VWAP, TWAP, POV, implementation shortfall) split large orders to cut market impact. A
**backtest engine** is either **vectorised** (fast, array maths on bars — good for research) or
**event-driven** (simulates each event and order — slower but realistic for intraday, options and
portfolio rules). Live trading needs **safeguards**: pre-trade limits, a **kill switch**, idempotent
order IDs, reconciliation with broker positions, and full audit logs. Regulatory rules for retail
algos are in [SEBI retail algo framework](sebi-retail-algo-framework.md); validation methods in
[robustness testing](../17-quant/robustness-testing.md) and [backtesting evidence](../05-technical-analysis/evidence-and-backtesting.md);
costs in [liquidity and slippage](../18-market-microstructure/liquidity-spread-slippage.md).

## Detailed explanation

### 1. Components and responsibilities
| Component | Does | Must guarantee |
|---|---|---|
| Market-data handler | Ticks/bars from broker WebSocket or vendor | Gap detection, reconnect, clock sync (NTP), timestamps in UTC |
| Feature/indicator engine | Indicators on closed bars | No look-ahead (use only closed bars) |
| Strategy | Produces **signals** (intent), not orders | Deterministic for the same inputs; versioned |
| Risk engine (pre-trade) | Checks every intended order | Limits below; rejects with a reason |
| OMS | Turns intents into orders; tracks states (new → open → partial → filled/cancelled/rejected) | Idempotency key per order; no duplicate sends on retry |
| Execution algo | Slices parent orders into child orders | Respects price bands, freeze qty, OPS threshold |
| Position/P&L service | Updates from fills | Uses broker fills, not assumed prices |
| Reconciliation | Compares our positions with broker positions/holdings | Runs intraday and end-of-day; mismatches halt new orders |
| Monitoring & alerts | Latency, rejections, P&L, drawdown, data staleness | Pages a human |
| Audit log | Append-only record of signals, orders, modifications, risk decisions, config | Tamper-evident; retained as required |

### 2. Pre-trade risk limits (engine policy) **[Strategy — typical values]**
```
max_order_value, max_order_qty (≤ exchange freeze qty), price within band and within X% of LTP (fat-finger),
max_position_per_symbol, max_gross_exposure, max_open_orders, max_orders_per_second (< exchange threshold),
daily_loss_limit → auto-flatten + disable, max_drawdown → disable strategy, no orders outside session times
```

### 3. Execution algorithms **[Fact — definitions]**
| Algo | Rule | Good for |
|---|---|---|
| **TWAP** | Equal slices over equal time intervals | Simple; predictable; can be gamed |
| **VWAP** | Slice in proportion to the expected intraday volume curve (U-shaped in India: heavy at open and close) | Benchmark = day VWAP; large passive orders |
| **POV** (percent of volume) | Trade a fixed % of market volume | Limits footprint; finish time uncertain |
| **Implementation shortfall (IS / arrival price)** | Trade faster when price drifts away, balancing impact vs timing risk (Almgren–Chriss) | Urgent orders |
| **Market making** (not execution of one order) | Quote both bid and ask continuously, earn the spread, manage inventory and adverse selection | Exchanges' designated market makers and HFT firms; needs co-location and exchange approval — not a retail strategy **[Opinion]** |
```
IS_bps = side × (avg_fill_price − decision_price) / decision_price × 10,000 + fees_bps + opportunity_cost_bps
VWAP_slippage_bps = side × (avg_fill_price − market_VWAP) / market_VWAP × 10,000      # side = +1 buy, −1 sell
child_qty_t (VWAP) = parent_qty × expected_volume_share_t
```
**[Opinion]** For retail-size orders in liquid Nifty 200 stocks, a single limit order near the touch
is usually enough; execution algos matter for illiquid stocks or large portfolios.

### 4. Backtest engines
| | Vectorised | Event-driven |
|---|---|---|
| How | Signals and returns as arrays; positions shifted by one bar | Event loop: market event → strategy → order → simulated fill → portfolio |
| Speed | Very fast (parameter scans) | Slower |
| Realism | Weak for intraday stops, partial fills, multi-leg options, margin | Models order types, queue, slippage, margin, expiry |
| Use | Research, screening of ideas | Final validation before paper trading |
Both must use the same cost model: brokerage, STT, exchange charges, stamp duty, GST, SEBI fee
([taxes and costs](../01-history-and-basics/taxes-and-costs.md)) plus slippage. Run on
**point-in-time data** ([data engineering](../23-financial-data/data-engineering.md)).

### 5. Release path **[Strategy]**
`research (vectorised) → event-driven backtest → walk-forward / out-of-sample → paper trading (≥ 1–3 months) → small live size → full size`
Kill criteria at each stage are in [strategy evaluation](../17-quant/strategy-evaluation-metrics.md) §4.

### 6. Live failure handling
- Broker/API down → stop new entries; manage open positions via exchange-resident stop orders where possible.
- Unknown order state after timeout → query, do not resend blindly (duplicate risk).
- Data feed stale > N seconds → pause signals.
- Reconciliation mismatch → kill switch for that account, alert.

## Formulas / examples (INR)
Example: buy 30,000 shares of a stock whose ADV is 6,00,000 (5 % of ADV) with VWAP over the day. If
14 % of the day's volume usually trades 09:15–09:45, the first child is 30,000 × 0.14 = **4,200 shares**.
Day VWAP ₹502.40, our average ₹502.90 → VWAP slippage = +10 bps; decision price ₹500.00 → IS ≈ **58 bps**
before fees (the stock drifted up while we bought).

## How to use it in trading/investing
- The suggestion engine (no auto-execution) still uses the same risk and cost model, so the
  user sees realistic expected outcomes.
- Store every suggestion with the data snapshot and strategy version (audit).

## Common mistakes
- Backtesting stops on daily bars as if filled exactly at the stop.
- Retrying orders on timeout → duplicate positions.
- No reconciliation; trusting internal position state.
- Ignoring freeze quantity and price bands in simulation.

## Sources
- Almgren, R. & Chriss, N. (2000), "Optimal Execution of Portfolio Transactions", *Journal of Risk* 3(2).
- Kissell, R. *The Science of Algorithmic Trading and Portfolio Management* (2013).
- Chan, E. *Algorithmic Trading* (2013) — backtest pitfalls.
- NSE — Freeze quantity and price band circulars: https://www.nseindia.com/regulations/exchange-communication-circulars
- SEBI circular — Broad guidelines on algorithmic trading (2012) and later updates: https://www.sebi.gov.in/legal/circulars/

---
id: ai.trading-systems.execution-costs-paper-and-live-safety
title: Transaction Costs, Slippage and Market Impact Models, Paper Trading, and Live-trading Safety Controls
domain: trading-systems
subdomain: trading-systems
topics: [transaction-costs, slippage, market-impact, execution-simulation, paper-trading, live-trading-safety, kill-switch, pre-trade-risk, order-authorization]
markets: [IN]
asset_classes: [equity, futures, options]
tech_stack: [python, decimal, postgresql]
doc_type: how-to
sources: [paper-almgren-chriss-2001, book-afml, std-nist-ai-rmf]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-06-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents, risk-manager]
related: [backtesting-engines-and-data.md, robustness-walk-forward-stress-monte-carlo.md, ../governance/regulation-licensing-and-authorization.md, ../../18-market-microstructure/liquidity-spread-slippage.md, ../../24-algo-trading/execution-and-backtest-infrastructure.md, ../../24-algo-trading/sebi-retail-algo-framework.md]
tags: [stt, brokerage, exchange-charges, gst, stamp-duty, spread, square-root-impact, participation-rate, paper-mode, live-mode, separation, authorization, kill-switch]
---

# Transaction Costs, Slippage, Market Impact, Paper and Live Safety

## Summary
Many strategies that look profitable before costs lose money after them — especially intraday and options. Retcom
models **every Indian charge** (`sim/charges.py`, dated rates from 2020-07) and **fills/slippage** (`sim/fills.py`),
and runs **paper trading only**. This doc gives the cost/impact model structure for ML signals and the safety controls
that separate paper from any future live mode. Spread/slippage basics: `../../18-market-microstructure/liquidity-spread-slippage.md`.

## Cost components (India) — values are **[Changes often]**: read from the dated rules table, never hardcode
| Component | Depends on | Source in code |
|---|---|---|
| Brokerage | Broker plan | Config per broker |
| STT/CTT | Segment, side, delivery vs intraday, option exercise | `sim/charges.py` (dated rates) |
| Exchange transaction charges, SEBI fee, IPFT | Segment, turnover | `sim/charges.py` |
| GST | On brokerage + exchange + SEBI charges | `sim/charges.py` |
| Stamp duty | Buy side, segment | `sim/charges.py` |
| **Spread** | Liquidity, time of day | `sim/fills.py` |
| **Slippage / impact** | Order size vs volume, volatility | `sim/fills.py` |

## Slippage and market-impact models
| Model | Formula (cost as fraction of price) | Use |
|---|---|---|
| Fixed bps | `c = k` | Liquid large caps, small size |
| Half-spread | `c = spread / 2` per side | Marketable orders |
| **Square-root impact** **[Strategy — empirical rule of thumb]** | `c ≈ Y · σ_daily · √(Q / ADV)` with Y ≈ 0.5–1 | Size-aware estimate for illiquid names |
| Almgren–Chriss (`paper-almgren-chriss-2001`) | Temporary + permanent impact; optimal execution trades off impact vs risk | Large orders split over time (not needed at retail size) |
Guard rails: cap participation (e.g. ≤ 1–5% of ADV), exclude stocks with wide spreads, apply extra slippage on gaps,
circuit limits (no fill at locked circuit — `../../02-official-sources/circuit-limits-and-surveillance.md`).
For ML signals: **evaluate after costs at the turnover the model produces**; high-turnover models need net-of-cost
targets or turnover penalties in the objective.

## Python: cost-aware net return (Decimal money)
```python
from decimal import Decimal, ROUND_HALF_UP


def net_pnl(
    qty: int, entry: Decimal, exit_: Decimal, charges: Decimal, slippage_bps: Decimal
) -> Decimal:
    """Long position P&L in INR after charges and symmetric slippage; rounding only at the output boundary."""
    if qty <= 0:
        raise ValueError("qty must be positive")
    slip = (entry + exit_) * Decimal(qty) * slippage_bps / Decimal(10_000)
    gross = (exit_ - entry) * Decimal(qty)
    return (gross - charges - slip).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
```
(`charges` comes from `sim/charges.py` for the trade date and segment.)

## Paper trading (current mode)
- Separate paper books per agent (`advisor/paper.py`), realistic fills and charges, same risk engine as a live system
  would use.
- Paper results after costs (n ≥ 30 per strategy) are the evidence for promotion and agent reweighting.
- Paper ≠ live: no queue position, no partial fills on illiquid strikes, no slippage from our own impact, no emotional
  execution — report these limits with results.

## Live-trading safety controls (design requirements; live trading is NOT enabled)
Retcom never places orders. If live execution is ever considered, all of these are prerequisites **[Strategy]**:
1. **Explicit written user authorisation** for that specific change, plus a compliance review (SEBI retail algo
   framework: broker-side controls, algo registration/identification — `../../24-algo-trading/sebi-retail-algo-framework.md`;
   regulation status in `../governance/regulation-licensing-and-authorization.md`).
2. **Hard separation:** different config, credentials, database schema, and code path for paper vs live; a live order
   function cannot be reached from paper code; the order-word Bash hook stays.
3. **Pre-trade risk checks** in code: max order value, max quantity vs ADV, price bands (no orders far from LTP), max
   open positions, daily loss limit, per-symbol exposure, F&O margin check, duplicate-order detection.
4. **Kill switch:** one action cancels open orders and blocks new ones; automatic trigger on loss limit, error rate,
   stale data, or disconnect.
5. **Human approval** per order initially (no autonomous execution of model signals).
6. **Audit log:** every signal, check, approval, order, fill, and error with timestamps (immutable).
7. **Experimental models never trade live**; only promoted strategies with paper evidence.

## Failure modes
Costs omitted or at today's rates for old trades; slippage ignored on gaps and illiquid strikes; paper results
presented as live; a shared function for paper and live orders; no kill switch.

## References
`paper-almgren-chriss-2001`, `book-afml`, NIST AI RMF (`std-nist-ai-rmf`); exchange charge circulars via the dated rules table.

## Related
[Backtesting engines & data](backtesting-engines-and-data.md) · [Robustness](robustness-walk-forward-stress-monte-carlo.md) · [Regulation & authorization](../governance/regulation-licensing-and-authorization.md) ·
[Liquidity, spread, slippage](../../18-market-microstructure/liquidity-spread-slippage.md) · [Execution infrastructure](../../24-algo-trading/execution-and-backtest-infrastructure.md) · [SEBI retail algo framework](../../24-algo-trading/sebi-retail-algo-framework.md)

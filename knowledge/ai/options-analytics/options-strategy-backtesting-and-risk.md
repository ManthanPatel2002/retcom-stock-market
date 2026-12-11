---
id: ai.options-analytics.options-strategy-backtesting-and-risk
title: Options Strategy Analytics, Payoff and Risk Engines, Options Backtesting with Expired-contract Data, and Agent Use
domain: quantitative-finance
subdomain: options-analytics
topics: [options-strategies, payoff-analysis, options-risk, scenario-analysis, options-backtesting, expired-contracts, margin, max-loss, liquidity-filters]
markets: [IN]
asset_classes: [options, index, futures]
tech_stack: [numpy, polars, decimal, postgresql]
doc_type: how-to
sources: [book-hull, paper-black-scholes-1973, lib-quantlib]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-06-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [option-trader, risk-manager, coding-agents]
related: [pricing-greeks-and-volatility-surface.md, ../trading-systems/backtesting-engines-and-data.md, ../trading-systems/execution-costs-paper-and-live-safety.md, ../../14-derivatives/option-strategy-selection-and-risk.md, ../../14-derivatives/oi-and-option-chain-analysis.md, ../../02-official-sources/fo-rules.md]
tags: [defined-risk, spreads, iron-condor, payoff-grid, scenario-grid, span-margin, expiry, physical-settlement, bid-ask, oi-filter, expired-options-history, survivorship]
---

# Options Strategy Analytics, Backtesting and Risk

## Summary
Strategy selection rules, strike/expiry rules, exits and adjustments are in
`../../14-derivatives/option-strategy-selection-and-risk.md`; chain analysis (OI, PCR, max pain) in
`../../14-derivatives/oi-and-option-chain-analysis.md`. Retcom's Option Trader uses **defined-risk structures only**,
chosen by premium, liquidity and max loss (`sim/payoff.py`, `sim/margin.py`, `advisor/options.py`). This doc covers
the analytics engine (payoff and scenario grids), how to backtest options honestly given India's data gaps, and how
agents should consume the results.

## Payoff and risk engine
- **Legs:** (instrument, strike, expiry, right, side, qty in lots, entry premium as Decimal).
- **Expiry payoff:** Σ legs intrinsic × lot × side − net premium − charges → max profit, max loss, breakevens
  (exact for defined-risk spreads).
- **Pre-expiry value:** reprice each leg with the surface (`pricing-greeks-and-volatility-surface.md`).
- **Scenario grid:** underlying ±1/2/3σ (or ±2/5/10%) × IV −30%/0/+30% × time (now, +1 day, expiry) → P&L table;
  the **worst cell must be within the risk budget** (0.5% of the agent sub-account per trade).
- **Margin:** SPAN + exposure from exchange files (`sim/margin.py`); margin blocks capital even for spreads (hedge
  benefit applies) — **[Changes often]** rules in `../../02-official-sources/fo-rules.md`.
- **Liquidity filters:** max bid-ask spread % of premium, min OI/volume per strike, avoid far-OTM strikes with stale quotes.

## Python: expiry payoff for a multi-leg position (Decimal)
```python
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal


@dataclass(frozen=True)
class Leg:
    right: Literal["C", "P"]
    strike: Decimal
    side: Literal[1, -1]  # +1 long, -1 short
    lots: int
    premium: Decimal  # per unit, paid (+) for long, received for short


def expiry_pnl(legs: list[Leg], spot: Decimal, lot_size: int) -> Decimal:
    total = Decimal("0")
    for leg in legs:
        intrinsic = (
            max(spot - leg.strike, Decimal("0"))
            if leg.right == "C"
            else max(leg.strike - spot, Decimal("0"))
        )
        total += (intrinsic - leg.premium) * leg.side * leg.lots * lot_size
    return total  # charges subtracted separately via sim/charges.py


def max_loss_on_grid(legs: list[Leg], strikes_grid: list[Decimal], lot_size: int) -> Decimal:
    """For spreads, the extremes occur at strikes and the tails; include 0 and a far-upper bound in the grid."""
    return min(expiry_pnl(legs, s, lot_size) for s in strikes_grid)
```

## Options backtesting (honest version)
| Issue | Rule |
|---|---|
| **Expired contract data** | Needs historical chains of expired options (bhavcopy has EOD per contract). Retcom gap: incomplete expired F&O history → options backtests cover only available windows; state the coverage. |
| Intraday option prices | EOD bhavcopy is not enough for intraday strategies; without intraday chains, intraday option backtests are **not credible** — paper-trade instead. |
| Fill prices | Use bid/ask (or mid ± half spread × factor), never last traded price on illiquid strikes. |
| Lot size and expiry calendar changes | Dated rules table (weekly expiries changed in 2024–2025; check current). |
| Physical settlement of stock options | Model ITM stock options at expiry (delivery obligation, margins rising near expiry) — or exit before expiry by rule. |
| Costs | STT on sell premium and on exercise, exchange charges — dated (`sim/charges.py`). |
| Selection bias | Strategies that sell premium look great until a tail event: include 2020-03 and big gap days; report worst trade and worst month. |

## How agents use it
- The Option Trader proposes structures from scanner output; the engine computes max loss, breakevens, margin and the
  scenario grid; the risk manager vetoes if the worst scenario or margin breaches limits.
- Agents never retype premiums or strikes — the candidate references the chain `snapshot_id` (trade-candidate schema).
- Bearish swing views may be routed to the Option Trader as defined-risk structures (consensus routing rule).

## Failure modes
Undefined-risk structures; LTP-based fills; ignoring physical settlement; backtesting on today's lot sizes; ignoring
gap risk; Greeks from a stale surface; floats for premiums.

## References
`book-hull`, `paper-black-scholes-1973`, QuantLib; exchange F&O rules via `../../02-official-sources/fo-rules.md`.

## Related
[Pricing, Greeks & surface](pricing-greeks-and-volatility-surface.md) · [Backtesting engines & data](../trading-systems/backtesting-engines-and-data.md) · [Costs & safety](../trading-systems/execution-costs-paper-and-live-safety.md) ·
[Option strategy selection](../../14-derivatives/option-strategy-selection-and-risk.md) · [OI & option chain](../../14-derivatives/oi-and-option-chain-analysis.md) · [F&O rules](../../02-official-sources/fo-rules.md)

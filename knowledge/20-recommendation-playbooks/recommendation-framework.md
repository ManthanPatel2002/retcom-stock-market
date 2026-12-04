# Recommendation Framework — shared schema, pipeline, regime filter, confidence

## Summary
Every suggestion the future engine makes (intraday, swing, positional, long-term, options,
commodities) follows the **same pipeline** and outputs the **same record**: instrument,
direction, entry, stop loss, targets, quantity, max loss in ₹, holding period, invalidation,
regime, evidence and a confidence band. Style-specific rules live in the playbooks
([intraday](intraday-playbook.md), [swing/positional](swing-positional-playbook.md),
[long-term](long-term-investing-playbook.md), [options](options-playbook.md),
[commodities](commodities-playbook.md)); this file defines what they share.
**[Strategy]** All thresholds here are starting values for backtesting, not proven facts.
**Not investment advice**; public suggestions need SEBI registration
([compliance](../08-behaviour-and-compliance/sebi-ra-ia-compliance.md)).

## Detailed explanation

### 1. Pipeline (code order)
```
1 universe      → liquidity + surveillance filters (no ASM/GSM/ESM stage ≥ 2, no T2T for intraday,
                  not in F&O ban for new F&O positions)           see 18-market-microstructure
2 regime        → market regime (trend, volatility, breadth, macro)   section 2 below
3 setup         → style playbook finds a candidate (rules + parameters + timeframe)
4 levels        → entry, stop, targets from the playbook (structure / ATR based)
5 event filter  → results, ex-dates, policy, expiry, budget inside holding window?   19-events
6 sizing        → quantity from risk budget and stop distance            16-risk-and-portfolio
7 portfolio     → heat, sector, correlation, margin limits
8 cost check    → net expectancy after costs + slippage > 0              01/taxes-and-costs
9 confidence    → evidence × regime fit × confluence × liquidity        section 4
10 output       → recommendation record (section 3), with disclosures
11 monitor      → state machine (section 5) until exit; log R-multiple to results registry
```
A candidate that fails any step is **dropped with a reason code** (logged, not shown).

### 2. Regime classifier (daily, before market open; recompute intraday only for VIX)
Inputs come from the index (Nifty 50 for large caps, Nifty Midcap 150 / Smallcap 250 for
those segments), India VIX and breadth data.
```
trend_regime:
  up      if close > SMA200 and SMA50 > SMA200 and SMA200 slope_20d > 0
  down    if close < SMA200 and SMA50 < SMA200 and SMA200 slope_20d < 0
  range   otherwise; refine with ADX(14) < 20 → "range", ADX > 25 → trending
vol_regime   (India VIX percentile over trailing 252 days):
  low     if pct < 30 ;  normal if 30–80 ;  high if pct > 80 ;  stress if VIX > 25 absolute
breadth_regime (% of Nifty 500 stocks above their 200-DMA):
  healthy if > 60% ; neutral 40–60% ; weak < 40% ; washed-out < 15% (contrarian watch)
macro_regime:
  easing     if repo cut in last 6 months and real_rate falling
  tightening if repo hiked in last 6 months or real_rate rising sharply
  neutral    otherwise          (inputs: 13-economics-macro)
```
**Allowed strategies by regime [Strategy — to be validated by backtest]**

| Regime | Long breakouts / momentum | Mean-reversion longs | Shorts | Option buying | Option selling | Long-term SIP/adds |
|---|---|---|---|---|---|---|
| Up + low/normal vol + healthy breadth | ✅ full size | ✅ pullbacks only | ❌ | ✅ directional | ✅ defined-risk | ✅ |
| Up + high vol | ✅ half size | ⚠️ | ❌ | ⚠️ IV dear | ✅ defined-risk only | ✅ |
| Range | ⚠️ only top RS stocks | ✅ | ⚠️ | ❌ (theta) | ✅ iron condor/credit spreads | ✅ |
| Down + normal vol | ❌ | ❌ | ✅ | ✅ puts | ⚠️ call credit spreads | ✅ staggered |
| Down + stress (VIX > 25) | ❌ | ❌ | ⚠️ gaps both ways | ⚠️ | ❌ naked; small defined-risk only | ✅ larger (valuation-led) |

### 3. Recommendation record (output schema)
| Field | Type / unit | Rule |
|---|---|---|
| `id`, `created_at` | UUID, UTC datetime | |
| `style` | enum: intraday, swing, positional, long_term, option_buy, option_sell, commodity | |
| `instrument` | exchange, symbol, segment, expiry, strike, option_type, lot_size | lot size from the dated rules table |
| `direction` | long / short / neutral (for option structures) | |
| `entry` | type (limit/stop/market-on-trigger), price ₹ Decimal, valid_until | entry must be within today's price band |
| `stop_loss` | price ₹ (or underlying level for options), type (hard/closing-basis) | long: stop < entry; distance between 0.5×ATR and 3×ATR of the timeframe |
| `targets` | list of (price ₹, % of quantity to exit) | sum of % = 100 or a trailing rule given |
| `trail_rule` | text code, e.g. `ATR_TRAIL(3)` / `SMA_CLOSE(20)` | |
| `quantity` | shares or lots (int) | from risk budget; ≥ 1 lot or dropped |
| `risk_inr` | Decimal ₹ = (entry − stop) × qty + est. costs | ≤ user risk per trade |
| `reward_risk` | Decimal | ≥ style minimum (intraday 1.5, swing 2, positional 2.5) |
| `margin_inr` | Decimal ₹ | F&O/MTF only |
| `holding_period` | expected min–max days | |
| `invalidation` | text + machine rule | e.g. "daily close below 1,420" |
| `regime` | snapshot of section 2 | |
| `events_in_window` | list | results, ex-date, expiry, policy |
| `evidence` | strategy_id + backtest stats (N trades, expectancy R, PF, max DD) | from results registry |
| `confidence` | low / medium / high + score 0–100 | section 4 |
| `costs_inr` | Decimal ₹ round trip | |
| `disclosures` | list | F&O risk text, research-analyst disclosure, conflicts |
| `reason` | ≤ 3 short bullets in plain English | |

Validation (reject if false): `qty > 0`; `risk_inr ≤ budget`; `reward_risk ≥ min`; stop on the
correct side; no target beyond the circuit limit for intraday; `expectancy_after_costs > 0`.

### 4. Confidence score (0–100) — **[Strategy]**
```
evidence   = clip(expectancy_R_after_costs / 0.3, 0, 1)   × min(1, N_trades / 100)   # weight 40
regime_fit = 1 if style allowed fully, 0.5 if ⚠️, 0 if ❌                           # weight 25
confluence = share of independent confirmations present (trend, volume, RS, level, MTF) # weight 20
liquidity  = 1 if impact cost < 0.05%, 0.5 if < 0.25%, else 0                           # weight 15
score = 40·evidence + 25·regime_fit + 20·confluence + 15·liquidity
band: high ≥ 70, medium 50–69, low < 50 (do not publish "low")
```
**[Fact]** The score ranks ideas; it is **not a probability of profit**. Never show it as "% chance".

### 5. Lifecycle (state machine)
`proposed → (entry hit) open → partial_exit → closed` or `proposed → expired` (entry not hit
by `valid_until`) or `open → stopped`. On close, store: exit price, R-multiple
`R = (exit − entry) / (entry − stop)` (sign-adjusted for shorts), MAE/MFE, holding days, costs.
Rolling 30-trade expectancy < 0 → strategy auto-paused for review
([strategy metrics](../17-quant/strategy-evaluation-metrics.md)).

## Formulas / examples (INR)
Swing long, capital ₹5,00,000, risk 1% = ₹5,000. Entry ₹1,500, stop ₹1,455 (structure low
minus 0.25×ATR), ATR(14) = ₹36.
```
risk_per_share = 1500 − 1455 = 45      (1.25 × ATR → within 0.5–3 ATR rule ✔)
qty            = floor(5000 / (45 + 1.0 est. cost/share)) = 108 shares
position_value = 108 × 1500 = ₹1,62,000 (32% of capital → check single-stock cap 20–25%!)
→ cap applies: qty = floor(0.25 × 5,00,000 / 1500) = 83 → risk_inr = 83 × 46 ≈ ₹3,818
target_1 = 1500 + 2 × 45 = 1590 (50%) ; target_2 = trail with 20-day low
reward_risk(T1) = 2.0 ✔
```
Confidence: backtest expectancy 0.25R over 180 trades → evidence = 0.83; regime up/normal
→ 1; confluence 4/5 = 0.8; impact cost 0.03% → 1 → score = 33.3 + 25 + 16 + 15 = **89 (high)**.

## How to use it in trading/investing
- Build the pipeline once; each playbook only supplies steps 3–4 and its own parameters.
- Show the user the **₹ max loss first**, then the target — loss framing reduces over-trading.
- Keep every dropped candidate's reason code: it is the best data for improving filters.

## Common mistakes
- Publishing ideas without a stop or without quantity (the user then sizes by emotion).
- Mixing styles: a failed intraday trade "converted" to a swing/long-term hold.
- Calibrating confidence on in-sample backtests (see [robustness](../17-quant/robustness-testing.md)).
- Ignoring regime: the same breakout rule has very different expectancy in up vs down markets.

## Sources
- Tharp, V. *Trade Your Way to Financial Freedom* (R-multiples, expectancy, position sizing).
- Faith, C. *Way of the Turtle* (rule-based systems, unit sizing).
- NSE — India VIX methodology: https://www.nseindia.com/products-services/indices-indiavix
- SEBI — Research Analysts Regulations, 2014 (as amended): https://www.sebi.gov.in/legal/regulations/
- Knowledge-base files linked above (regime inputs, sizing, events, costs).

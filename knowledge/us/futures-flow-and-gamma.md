# US Equity-Index Futures, Options Flow, Gamma Exposure and OPEX Effects

## Summary
US equity-index futures trade on **CME Globex** almost 24 hours (Sun 18:00 – Fri 17:00 ET, daily
break 17:00–18:00). The main contracts are **E-mini S&P 500 (ES, $50 × index)** and **E-mini
Nasdaq-100 (NQ, $20 × index)**, with micro versions (MES $5, MNQ $2), Russell 2000 (RTY) and Dow (YM).
They expire quarterly (Mar/Jun/Sep/Dec) and are the **live US sentiment signal during Indian
trading hours**. On the options side, traders watch **options flow** (large trades on the OPRA tape)
and estimate **dealer gamma exposure (GEX)**: when dealers are long gamma, their hedging dampens moves
and can **pin** prices near big strikes into **OPEX**; when short gamma, hedging amplifies moves.
These are models built on assumptions, not facts — test before use.

## Detailed explanation

### 1. CME equity-index futures **[Changes often — margins]**
| Contract | Multiplier | Tick | Tick value | Notional at index 7,000 / 25,000 |
|---|---|---|---|---|
| E-mini S&P 500 (ES) | $50 | 0.25 | $12.50 | $350,000 |
| Micro E-mini S&P (MES) | $5 | 0.25 | $1.25 | $35,000 |
| E-mini Nasdaq-100 (NQ) | $20 | 0.25 | $5.00 | $500,000 (at 25,000) |
| Micro Nasdaq (MNQ) | $2 | 0.25 | $0.50 | $50,000 |
| E-mini Russell 2000 (RTY) | $50 | 0.10 | $5.00 | — |
| E-mini Dow (YM) | $5 | 1.00 | $5.00 | — |
- **[Fact]** Quarterly expiries H (Mar), M (Jun), U (Sep), Z (Dec); final settlement = **special
  opening quotation** on the third Friday. Volume rolls to the next contract about **8 days before
  expiry** (the Thursday of the week before).
- **[Fact]** Margin is set by CME (SPAN) and raised in volatile periods; brokers add house margin.
- **Fair value**: futures trade above spot by financing cost minus dividends. The "futures vs fair
  value" number quoted before the open tells where the cash index will open.
- Price limits: see [circuit-breakers-and-halts](circuit-breakers-and-halts.md) (±7% overnight).
- **CFTC Commitments of Traders (COT)**: weekly positions by trader type (Tuesday data, published
  Friday 15:30 ET) — the closest US analogue to NSE's daily participant-wise OI, but weekly.
- India comparison: Nifty futures lot ~₹15–20 lakh, monthly expiry (last Tuesday), trade 09:15–15:30
  only; GIFT Nifty (NSE IX) trades ~21 hours in USD. See [futures pricing](../14-derivatives/futures-pricing-basis-rollover.md).

### 2. Options flow
- **What it is**: watching individual large option trades on the consolidated options tape (OPRA):
  **sweeps** (order split across exchanges to fill fast → urgency), **blocks** (one large print),
  trades at the ask (buyer-initiated) vs bid, and volume far above open interest ("unusual activity").
- **What you cannot see**: whether a trade opens or closes a position (only next-day OI change
  hints at it), whether it is a hedge, and the other legs of a spread done separately.
- Aggregates published free: **Cboe put/call ratios** (total, index, equity) daily; OCC volume and
  OI by product daily.
- **[Opinion]** Single "unusual" trades are weak signals; aggregated, sign-corrected flow has some
  short-term predictive power in academic studies (informed trading before news), but most retail
  "flow alerts" are noise **[Uncertain]**.

### 3. Dealer gamma exposure (GEX), vanna and charm
- **Idea**: market makers (dealers) who sell options hedge their delta. If dealers are **net long
  gamma**, they **sell rallies and buy dips** → lower realised volatility, mean reversion, pinning
  near large strikes. If **net short gamma**, they **buy rallies and sell dips** → trend, higher
  volatility. The **gamma-flip (zero-gamma) level** is the index level where net dealer gamma changes sign.
- **Key assumption [Uncertain]**: the standard model assumes customers are net **buyers of puts**
  and net **sellers of calls** (dealers long calls, short puts). This is often wrong (call buying
  waves in 2020–21; 0DTE flows change intraday). Vendors use proprietary adjustments.
- **Vanna** (change of delta when IV changes) and **charm** (change of delta as time passes) create
  predictable hedge flows: when IV falls after an event, dealers short puts get shorter delta → they
  buy back hedges → "vol crush rally". Into OPEX, charm flows support the market; after OPEX the
  "unclamping" can raise volatility.
- **OPEX week / pinning**: large open interest at round strikes (e.g., SPX 7,000, SPY 700) can hold
  the index near that strike into the expiry. Evidence of pinning exists for single stocks with heavy
  OI (Ni, Pearson & Poteshman 2005) **[Fact — study]**; index-level OPEX effects are debated.
- India parallel: **max pain** and OI walls on Nifty weekly expiry — see [OI and option chain](../14-derivatives/oi-and-option-chain-analysis.md).

### 4. Quad witching and rebalance flows
- Third Friday of Mar/Jun/Sep/Dec: stock options, index options and index futures expire, and S&P
  (and in December, Nasdaq-100) rebalances take effect at the close → closing auctions of tens of
  billions of dollars **[Fact]**. Price impact is usually small but volume is huge; data from that day
  must be flagged in volume-based features.

## Formulas / examples (USD)
```
futures_fair_value = S × (1 + r × days/360) − PV(dividends to expiry)
basis              = F − S
premium_vs_fair    = F_market − futures_fair_value      # >0 → cash expected to open higher
implied_open       = S_prev_close + premium_vs_fair
contract_PnL (ES)  = (F_exit − F_entry) × 50 × contracts
GEX_strike (per 1% move, $) = OI × gamma × 100 × S × (S × 0.01) × sign     # sign: +1 calls, −1 puts (naive dealer convention)
GEX_total          = Σ over strikes and expiries GEX_strike
put_call_ratio     = put_volume / call_volume
```
Worked example (fair value): S&P 500 = 7,000; r = 4.0%; 60 days to expiry; dividends to expiry ≈ 18
index points (PV). Fair value = 7,000 × (1 + 0.04 × 60/360) − 18 = 7,000 × 1.006667 − 18 = **7,028.67**.
ES trades at 7,050 at 08:45 ET → +21.3 above fair → cash S&P implied to open about **+0.3%**.

Worked example (ES P&L): long 1 ES at 7,020, exit 6,985 → (−35) × $50 = **−$3,500**. Same move on MES = −$350.

Worked example (GEX at one strike): SPX = 7,000; 7,000-strike calls OI 50,000 with gamma 0.0012;
puts OI 80,000 with gamma 0.0011. Per 1% move: calls = 50,000 × 0.0012 × 100 × 7,000 × 70 = **$2.94bn**;
puts = −80,000 × 0.0011 × 100 × 7,000 × 70 = **−$4.31bn**; net **−$1.37bn** at that strike (short
gamma under the naive convention).

## How to use it in trading/investing
- **[Strategy]** For Indian pre-open models: use **ES and NQ change from the prior US close to
  09:00 IST**, not just the US cash close; overnight ES moves capture post-close US earnings and Asian news.
- **[Strategy]** Add a **"US OPEX week"** and **"quad witching day"** flag to US-regime features; avoid
  reading big closing volumes on those days as accumulation.
- **[Strategy]** Use GEX only as a **context feature** (expected volatility regime), never as a
  stand-alone signal, until our own backtest shows value; record the vendor/assumption used.
- **[Strategy]** Track the Cboe equity put/call ratio (5-day average) as a sentiment extreme gauge
  (contrarian at extremes) — test before use.

## Limitations and common mistakes
- Treating GEX numbers as observed facts; they are estimates with unknown dealer positioning.
- Forgetting that ES fair value changes with rates and dividends; comparing raw futures vs cash.
- Using the front contract across a roll without back-adjusting (fake gaps in continuous series).
- Reading single "whale" option prints as directional bets (many are hedges or spread legs).

## Sources
- CME Group — E-mini S&P 500 contract specifications: https://www.cmegroup.com/markets/equities/sp/e-mini-sandp500.contractSpecs.html
- CME Group — E-mini Nasdaq-100 contract specifications: https://www.cmegroup.com/markets/equities/nasdaq/e-mini-nasdaq-100.contractSpecs.html
- CME Group — Micro E-mini equity index futures: https://www.cmegroup.com/markets/equities/micro-e-mini-equity-index-futures.html
- CME Group — Understanding fair value: https://www.cmegroup.com/education/courses/introduction-to-equity-index-products/understanding-fair-value.html
- CFTC — Commitments of Traders: https://www.cftc.gov/MarketReports/CommitmentsofTraders/index.htm
- Cboe — Daily market statistics (put/call ratios): https://www.cboe.com/us/options/market_statistics/daily/
- OCC — Volume and open interest reports: https://www.theocc.com/market-data/market-data-reports/volume-and-open-interest
- OPRA — Options Price Reporting Authority: https://www.opraplan.com/
- Ni, Pearson & Poteshman (2005), "Stock price clustering on option expiration dates", Journal of Financial Economics: https://doi.org/10.1016/j.jfineco.2004.08.005
- SEC — Roundtable on options market structure: https://www.sec.gov/files/roundtable-options-market-structure.pdf

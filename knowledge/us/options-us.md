# US Options — Equity, ETF and Index Options Compared with Indian F&O

## Summary
US listed options trade on ~18 options exchanges and all clear through the **OCC**. One contract
normally covers **100 shares** (multiplier $100). **Stock and ETF options** (AAPL, SPY, QQQ) are
**American-style** (exercisable any day) and **physically settled** in shares. **Index options**
(SPX, NDX, RUT, VIX) are **European-style** and **cash-settled**. Expiries range from **same-day
(0DTE)** — SPX, SPY and QQQ now have an expiry every trading day — to **LEAPS** up to ~3 years.
0DTE contracts were a record **66.2% of SPX options volume in July 2026** (Cboe). India by contrast
has European-style options only, large lot values (₹15–20 lakh), one weekly-expiry index per exchange
(Nifty on Tuesday, Sensex on Thursday), and STT on options. See [fo-rules](../02-official-sources/fo-rules.md).

## Detailed explanation

### 1. Product types
| Product | Style | Settlement | Multiplier | Expiries | Notes |
|---|---|---|---|---|---|
| Single-stock options (AAPL, NVDA…) | American | Physical (100 shares) | 100 | Monthly (3rd Fri), weeklies on many names, quarterlies, LEAPS | Early assignment possible |
| ETF options (SPY, QQQ, IWM) | American | Physical (ETF shares) | 100 | **Daily** for SPY/QQQ (IWM most days), monthly, LEAPS | PM-settled; most liquid retail products |
| **SPX** (Cboe, exclusive) | European | Cash | $100 × index | Monthly (**AM-settled**, SET on 3rd Friday open), SPXW weeklies/dailies (**PM-settled**) | Index ~7,000 → notional ~$700,000 per contract |
| **XSP** (Mini-SPX) | European | Cash | $100 × (SPX/10) | Daily | Smaller size for retail |
| NDX, RUT | European | Cash | 100 | Monthly + weeklies/dailies | Wide spreads |
| VIX options | European | Cash on VIX special opening quotation (VRO) | 100 | Wednesday expiry, weeklies | Priced off VIX **futures**, not spot VIX |
- **[Fact]** Exercise and assignment: OCC **auto-exercises** any equity option **≥ $0.01 in the money**
  at expiry (exercise by exception) unless the holder instructs otherwise. Holders can submit
  exercise decisions until 17:30 ET on expiry day, so **after-hours news can change whether you are
  assigned** ("pin risk").
- **[Fact]** Assignment is random across short positions (OCC assigns to brokers; brokers assign
  to customers randomly or FIFO).
- **[Fact]** Penny pricing: many options trade in $0.01 increments below $3.00 and $0.05 above;
  SPY/QQQ/IWM in $0.01 throughout.
- **[Fact]** Position limits for equity options range from 25,000 to 250,000 contracts per side
  depending on the stock's volume/float; SPX has no fixed position limit (reporting thresholds apply).
- Adjustments: splits, special dividends and mergers create **adjusted (non-standard) contracts**
  with odd deliverables — check the OCC information memo.

### 2. Early assignment (American style) — the main US-only risk
- **Short call before ex-dividend**: if the call is deep ITM and its remaining **time value <
  dividend**, the holder will often exercise the day before the ex-date to capture the dividend → the
  short is assigned and loses the dividend (short stock on ex-date owes the dividend).
- **Short deep-ITM put**: holders may exercise early when interest earned on the strike exceeds the
  put's time value (more common when rates are high).
- **Spreads**: if the short leg is assigned, the account suddenly holds stock (long or short) → can
  trigger a margin call over a weekend.
- Index options (SPX) are European → **no early assignment** — one reason professionals prefer SPX
  for short premium.

### 3. Margin for options (Cboe/FINRA strategy-based, Reg T accounts) **[Changes often]**
```
long option            = pay 100% of premium (LEAPS > 9 months may be 75% marginable)
naked short equity put/call  = premium + max(20% × underlying − OTM_amount, 10% × strike (put) or 10% × underlying (call)) × 100
naked short broad index      = same formula with 15% instead of 20%
defined-risk spread    = max loss (width × 100 − credit)
```
Portfolio-margin accounts use risk-based stress scenarios (±8% to ±15% moves) — similar in spirit to
India's SPAN.

### 4. 0DTE options
- **[Fact]** Cboe added Tuesday/Thursday SPX expiries in 2022, giving daily expiries; SPY and QQQ
  followed. 0DTE share of SPX volume: ~59% in 2025, record **63% (Feb 2026)** and **66.2% (Jul 2026)**.
- Retail participation grew; most 0DTE volume is in **defined-risk** spreads (Cboe data) **[Uncertain]**.
- Effects: intraday dealer hedging flows can dampen or amplify moves (see
  [futures-flow-and-gamma](futures-flow-and-gamma.md)); gamma is extreme near the close.
- India parallel: Nifty weekly expiry Tuesday (expiry-day option volumes dominate NSE totals);
  SEBI cut weeklies to one index per exchange in Nov 2024 because of retail losses. The US regulator
  has **not** restricted 0DTE.

### 5. US vs Indian options — side by side
| Item | US | India |
|---|---|---|
| Contract size | 100 shares (e.g., AAPL $230 → $23,000 notional) | Lot so that value is ₹15–20 lakh (~$17–23k) at introduction |
| Style | Stock/ETF American; index European | All European |
| Settlement | Stock/ETF physical; index cash | Stock physical; index cash |
| Expiries | Daily (SPX/SPY/QQQ), weekly, monthly, quarterly, LEAPS (~3 y) | Weekly only Nifty (NSE, Tue) and Sensex (BSE, Thu); monthly for others; quarterly/half-yearly long-dated on indices |
| Exercise | Any day (American); auto-exercise ≥ $0.01 ITM | At expiry only |
| Transaction tax | None (small regulatory fees) | STT on sell premium and on exercise (raised from 1 Apr 2026) |
| Commission | $0–0.65/contract | ₹20 flat/order typical + exchange charges |
| Client limits | Broker approval tiers; position limits | Segment activation; SEBI position limits; MWPL ban list |
| OI publication | OCC/OPRA once a day (morning, for prior day) | Intraday OI snapshots, participant-wise OI daily |
| Tax (Indian resident) | Gains in foreign options: generally business income or capital gains per facts — see [investing-from-india](investing-from-india.md) | Non-speculative business income |

## Formulas / examples (USD)
```
contract_value     = option_price × 100
breakeven_call     = strike + premium ;  breakeven_put = strike − premium
early_exercise_check_call = (time_value_call < dividend) and (ex_date == next trading day)
time_value         = option_price − max(0, S − K)          # call
cash_settlement_SPX = max(0, SET − K) × 100                 # call, AM-settled monthly
```
Worked example (early assignment): you are short an AAPL 200 call when AAPL = $230, call = $30.10;
AAPL pays $0.26 dividend tomorrow (ex-date). Time value = 30.10 − 30.00 = **$0.10 < $0.26** → expect
assignment tonight. You will be short 100 shares on the ex-date and owe the $26 dividend. Fix: buy
back the call or roll before the close.

Worked example (SPX AM settlement): you hold an SPX 7,000 call expiring on the third Friday.
Thursday close 7,030, but Friday's special opening quotation (SET) prints **6,980** after bad
overnight news → settlement value = 0. AM-settled options can lose all value at the open with no
chance to exit.

Worked example (naked put margin): sell 1 put, strike $95, on a $100 stock for $2.00. OTM amount $5.
Requirement = 2.00 + max(0.20 × 100 − 5, 0.10 × 95) = 2.00 + max(15, 9.5) = $17 × 100 = **$1,700**.

## How to use it in trading/investing
- **[Strategy]** Prefer **SPX/XSP** (European, cash) for index premium-selling ideas; prefer
  **defined-risk** structures for any US suggestion (same as our Indian options playbook).
- **[Strategy]** Before suggesting short calls/covered calls, check the **ex-dividend calendar**.
- **[Strategy]** Earnings: IV rises into the report and collapses after (IV crush). Use the
  options-implied move (ATM straddle ÷ price) as the expected earnings move; compare with history.
- For Indian residents: options trading abroad via LRS has legal limits — RBI LRS rules restrict
  margin and leveraged trading abroad; check [investing-from-india](investing-from-india.md) before
  suggesting any US derivatives to an Indian user.
- Greeks, pricing, strategy payoffs are universal: [option Greeks](../14-derivatives/option-greeks-in-depth.md),
  [pricing models](../14-derivatives/option-pricing-models.md) (use a binomial/American model for
  stock options), [strategies](../01-history-and-basics/option-strategies.md).

## Limitations and common mistakes
- Using Black-Scholes (European) for US stock options with dividends; it misprices early exercise.
- Forgetting the 100 multiplier when sizing.
- Holding short ITM options into expiry and getting assigned on Friday night → weekend gap risk.
- Confusing SPX (AM monthly) and SPXW (PM) settlement.
- Treating 0DTE as "cheap lottery tickets": most expire worthless.

## Sources
- OCC — Characteristics and Risks of Standardized Options (ODD): https://www.theocc.com/company-information/documents-and-archives/options-disclosure-document
- OCC — Exercise by exception and expiration processing: https://www.theocc.com/clearance-and-settlement/clearing/expiration-processing
- Cboe — SPX options specifications: https://www.cboe.com/tradable_products/sp_500/spx_options/specifications/
- Cboe — Market metrics: derivatives July 2026 volume highlights (0DTE 66.2%): https://www.cboe.com/insights/posts/market-metrics-that-matter-derivatives-july-2026-volume-highlights
- Cboe — The state of the options industry 2025: https://www.cboe.com/insights/posts/the-state-of-the-options-industry-2025
- Cboe — Margin manual: https://cdn.cboe.com/resources/membership/Margin_Manual.pdf
- FINRA — Rule 4210 options margin: https://www.finra.org/rules-guidance/rulebooks/finra-rules/4210
- SEC Investor.gov — Investor bulletin: an introduction to options: https://www.investor.gov/introduction-investing/investing-basics/investment-products/options
- NSE — Equity derivatives contract specifications: https://www.nseindia.com/products-services/equity-derivatives-contract-specifications

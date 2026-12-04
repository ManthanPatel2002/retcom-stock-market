# Risk of Ruin and Drawdown Control

## Summary
**Risk of ruin** is the chance that an account falls to a level where trading has to stop
(for example −50%), even with a strategy that has a positive edge. It depends on four
things: **edge** (win rate and payoff), **risk per trade**, **correlation between trades**
and **the ruin threshold**. Bet size matters most. The same strategy that is safe at 1% risk
per trade becomes dangerous at 5%. **Drawdown control** means rules that cut risk
automatically as losses mount: daily and weekly loss limits, equity-curve scaling and
strategy pauses. Basic sizing, Kelly and metrics are in
[risk management](../05-technical-analysis/risk-management-position-sizing.md). This file
adds ruin maths and the drawdown rules an engine must enforce.

## Detailed explanation

### 1. Closed-form approximations
**Equal win/loss sizes (coin-flip model)**:
```
edge = p − q              (q = 1 − p)
RoR  ≈ ((1 − edge) / (1 + edge)) ^ U        U = capital units at risk = ruin_distance / risk_per_trade
```
Example: p = 0.55, risk 2% per trade, ruin = losing 50% → U = 25 →
RoR ≈ (0.90/1.10)^25 = **0.66%**. At 5% risk, U = 10 → (0.818)^10 = **13.4%**.

**Unequal payoff (diffusion approximation)**: with mean R-multiple μ and SD σ per trade,
risk fraction f, ruin drawdown D:
```
RoR ≈ exp( −2 × (μ·f) × D / (σ·f)² ) = exp( −2 μ D / (σ² f) )
```
Example: μ = 0.35R, σ = 1.4R, f = 2%, D = 0.5 → exp(−2 × 0.35 × 0.5 / (1.96 × 0.02)) =
exp(−8.93) ≈ **0.013%**. At f = 5%: exp(−3.57) ≈ **2.8%**. These are approximations: use Monte
Carlo for decisions.

### 2. Monte Carlo (code-ready)
```
inputs: list of historical trade R-multiples (≥ 100), risk_fraction f, n_trades, ruin_level
for run in 1..10,000:
    equity = 1 ; peak = 1
    for t in 1..n_trades:
        R = random.choice(R_list)            # bootstrap; use block bootstrap if trades cluster
        equity *= (1 + f × R − cost_fraction)
        peak = max(peak, equity) ; dd = 1 − equity/peak
        if equity ≤ 1 − ruin_level: ruined += 1; break
outputs: P(ruin), distribution of max drawdown (median, 95th pct), time-to-recover distribution
```
**Computed example** (win 45%, win +2R, loss −1R, 500 trades, 5,000 runs, ruin = equity
falls to 50% of start):

| Risk per trade | P(ruin) | Median max DD | 95th pct max DD |
|---|---|---|---|
| 1% | 0.0% | 11% | 18% |
| 2% | 0.0% | 22% | 33% |
| 5% | 1.9% | 48% | 66% |
| 10% | 16% | 74% | 90% |
Full Kelly for this edge = p − q/b = 0.45 − 0.55/2 = **17.5%**. That shows why full Kelly is
psychologically and practically impossible: ~90% drawdowns are normal at even half of it.

### 3. Drawdown-control rules (engine-enforced) **[Strategy — typical values]**
| Rule | Trigger | Action |
|---|---|---|
| Daily loss limit | Day P&L ≤ −2R or −2% of capital (intraday traders: −1.5%) | No new trades today |
| Weekly loss limit | Week ≤ −4% | Half size next week |
| Equity-curve scaling | Account DD from peak ≥ 10% | Risk per trade × 0.5; ≥ 20% → × 0.25 and review |
| Strategy pause | Rolling 30-trade expectancy < 0 **or** strategy DD > 1.5 × backtest max DD | Disable strategy, re-validate |
| Consecutive losses | 5 losses in a row | Cool-off: 1 day (intraday), review checklist |
| Correlated heat | Open risk in one sector/factor > 3% | Block new trades in that group |
| Volatility spike | India VIX > 25 or 1-day index move > 3% | Halve size for new trades; no naked short options |
Recovery: return to normal size only after a new equity high, or after +½ of the drawdown is
recovered (choose one rule and keep it fixed).

### 4. Why drawdowns are larger in real life
- Trades are **correlated** (many longs in a falling market) → losing streaks cluster.
- **Gaps** jump over stops (results, global news, circuit limits) → losses > 1R.
- **Regime change**: backtest edge fades.
Rule of thumb **[Opinion]**: expect live max drawdown of **1.5–2×** the backtest max drawdown.

### 5. Risk scenarios the engine must plan for (stress list)
| Scenario | Indian example **[Fact]** | What breaks | Control **[Strategy]** |
|---|---|---|---|
| Market crash / MWCB halt | 23 Mar 2020: index circuit breaker hit, trading halted (see [COVID 2020](../06-crises-and-cycles/covid-2020.md)) | Stops cannot execute during halt; reopen far away | Size by gap risk, not by stop distance; cap gross exposure |
| Overnight gap | Results, global sell-offs, election-day moves (4 Jun 2024) | Loss > 1R | Max loss per position assuming a gap = 2–3× ATR; avoid holding into binary events |
| Stock circuit lock | Small caps locked at lower circuit for days | Cannot exit at any price | Liquidity filter; position ≤ small % of ADV |
| Volatility spike / IV crush | VIX doubling in a week; IV falling after results | Short options lose fast; long options lose after event | Vega limits; event calendar ([events](../19-events/event-calendar.md)) |
| Exchange outage | 24 Feb 2021: NSE halted trading for several hours because of a telecom-link problem, then extended the session | Cannot exit or hedge on that exchange | Keep BSE access for cash stocks; avoid max leverage on expiry days |
| Broker outage / app failure | Frequent on high-volume days (broker app glitches) | Orders not placed or cancelled | Second broker or call-and-trade number; SL orders placed at the exchange, not only in the app |
| Broker default / misuse of client assets | Karvy Stock Broking (2019) pledged client shares for its own borrowing | Client securities/funds at risk | Check holdings in **CDSL/NSDL CAS**, not only the broker app; SEBI has since tightened segregation and pledge rules |
| Margin shortfall | Exchange raises margin on volatile stocks; SPAN jumps after a big move | Forced square-off, penalty | Keep a 30–50% margin buffer for F&O **[Opinion]** |
| Expiry risk | Expiry-day gamma moves; physical settlement of ITM stock options | Large losses or delivery obligation | Close or roll stock options before the physical-settlement window ([F&O on brokers](../brokers/fno-on-brokers.md)) |
| Regulatory change | SEBI F&O changes Nov 2024 (lot sizes, one weekly expiry per exchange) | Strategy stops working | Store rules as dated data ([rules spec](../02-official-sources/rules-data-spec.md)) |
| Corporate surprise | Auditor resignation, fraud disclosure (e.g. [Satyam](../06-crises-and-cycles/satyam-2009.md)) | Stock gaps down 20–80% | Governance filters ([red flags](../03-fundamental-analysis/earnings-quality-red-flags.md)); single-stock cap |

**[Strategy]** Run every portfolio through these as **scenario tests**: apply the shock
(e.g. index −10% gap, VIX +50%, one holding −50%), recompute P&L and margin, and block new
suggestions if the stressed loss exceeds the user's risk limit (see VaR/stress testing in
[statistics](../17-quant/statistics-for-markets.md)).

## Formulas / examples (INR)
Account ₹10,00,000, risk 1% (₹10,000). After −₹1,20,000 (−12% DD) the equity-curve rule
halves risk to **₹4,400** (0.5% of ₹8,80,000). A breakout trade with ₹22 stop distance →
qty = floor(4,400 / 22) = **200 shares** instead of 409 at full risk.
Recovery maths: −12% needs **+13.6%** to get back to the peak.

## How to use it in trading/investing
- Run the Monte Carlo on every strategy before release. Publish its 95th-percentile drawdown to
  the user as "plan for at least this".
- Default user risk per trade: **0.5–1%** (swing/positional), **0.25–0.5%** (intraday, options
  buying). Never above 2% in the engine.
- Store the account peak and drawdown state so the rules in section 3 work across sessions.

## Common mistakes
- Thinking a positive-expectancy system cannot blow up.
- Increasing size after losses to "win it back" (the opposite of the rules above).
- Using a backtest's max drawdown as the worst case.
- Ignoring that options and leverage make the loss per trade larger than the stop implies.

## Sources
- Vince, R. *The Mathematics of Money Management* (1992) — optimal f, ruin.
- Kelly, J. L. (1956), *Bell System Technical Journal* 35(4).
- Thorp, E. O. (2006), "The Kelly Criterion in Blackjack, Sports Betting and the Stock Market", *Handbook of Asset and Liability Management*.
- Feller, W. *An Introduction to Probability Theory and Its Applications*, Vol. 1 — gambler's ruin.
- Monte Carlo table computed in Python on 2026-12-04 (illustrative edge, not a real strategy).
- NSE press release on the 24 Feb 2021 trading halt (telecom link issue): https://www.nseindia.com/resources/exchange-communication-press-releases
- SEBI order on Karvy Stock Broking (misuse of client securities, 2019): https://www.sebi.gov.in/enforcement/orders/

# Trade Management — From Order to Exit

## Summary
Trade management is everything between "setup found" and "trade closed": the pre-trade
checklist, how to enter (limit, stop, staged), when to **add** (pyramid), when to **reduce**
(scale out), how to **trail**, what to do on **gaps** and **events**, when to **re-enter**,
and what to **log**. Good management cannot fix a strategy with no edge, but bad management
can easily destroy one that has an edge. Stop and target formulas (ATR, chandelier,
structure, R-multiple targets, break-even rule) are in
[stop loss and targets](../05-technical-analysis/stop-loss-and-targets.md). This file adds
the decision rules around them.

## Detailed explanation

### 1. Pre-trade checklist (all must pass) **[Strategy]**
1. Setup matches a validated strategy ID (not "looks good").
2. Regime allows the style ([framework](../20-recommendation-playbooks/recommendation-framework.md)).
3. Stop is at a level that **invalidates the idea** (structure), not an arbitrary ₹ amount.
4. Size from risk budget; total open risk ("heat") after entry ≤ limit.
5. No disqualifying event before the planned exit (results, ex-date, policy, expiry for F&O).
6. Liquidity: expected slippage ≤ 10% of the stop distance.
7. Reward-to-risk to first target ≥ style minimum.

### 2. Entry methods
| Method | When | Rule |
|---|---|---|
| **Buy-stop above trigger** | Breakouts | Stop-limit at `trigger + 0.1–0.2 × ATR`, limit `+0.5% cap`; cancel if not filled in N bars |
| **Limit at pullback** | Trend pullbacks, mean reversion | Limit at support/EMA zone; accept missing some trades |
| **Close-confirmation** | Swing/positional | Enter next open if the daily **close** is beyond the level (fewer false breaks, worse price) |
| **Staged entry** | Long-term / volatile names | 2–3 tranches (e.g. 40/30/30) at predefined levels or dates; the stop applies to the full planned size |
**[Fact]** Market orders in thin stocks can fill far from the last price; NSE allows market
orders, but a limit with a cap protects against bad fills (see
[liquidity and slippage](../18-market-microstructure/liquidity-spread-slippage.md)).

### 3. Pyramiding (adding to winners) **[Strategy]**
```
add only if: open profit ≥ +1R and price makes a new valid trigger (new breakout or pullback hold)
add size  : ≤ 50% of the initial unit (decreasing pyramid: 100% → 50% → 25%)
after add : move the stop for the WHOLE position so that total risk ≤ initial risk (1R)
max units : 3–4 per instrument (Turtle rule: add every +0.5N up to 4 units, N = ATR20)
```
Example: buy 200 @ ₹500, stop ₹480 (risk ₹4,000). At ₹530 (+1.5R) add 100. New stop ₹505
for all 300. Result if the new stop is hit: 200 × (505 − 500) + 100 × (505 − 530) =
+₹1,000 − ₹2,500 = **−₹1,500**, which is less than the initial risk of ₹4,000 ✔.

### 4. Scaling out vs all-or-nothing
| Approach | Pros | Cons |
|---|---|---|
| Single exit (target or trail) | Simplest; best expectancy for trend systems (keeps fat right tail) | Big give-backs |
| Partial (50% at 1.5–2R, trail the rest) | Smoother equity, psychological comfort | Cuts the biggest winners; often lower expectancy |
| Thirds (1R / 2R / trail) | Balance | More costs (more exits) |
**[Opinion]** For trend-following, partials usually lower expectancy. For mean reversion,
fixed targets are natural. Decide by backtest, per strategy, and never change mid-trade.

### 5. Trailing method by style
| Style | Default trail **[Strategy]** |
|---|---|
| Intraday | VWAP or 5-min swing low; hard exit by 15:15 (MIS auto square-off ~15:20, broker-dependent) |
| Swing | 2–3 × ATR(14) chandelier, or close below 10/20 EMA after +1R |
| Positional | Close below 50-DMA, or a 3 × ATR weekly trail |
| Long-term | No price trail; exit on thesis break or valuation (see [long-term playbook](../20-recommendation-playbooks/long-term-investing-playbook.md)) |

### 6. Gaps, circuits and events
```
if open gaps beyond stop: exit at open (or first 5-min bar low break) — do not "wait for a bounce"
record actual R (e.g. −1.6R) — this is real risk; feed it to ruin Monte Carlo
if stock hits lower circuit: you may be unable to exit → size small in circuit-prone (5%/10% band) stocks
before results/ex-date/policy: either (a) exit, (b) reduce to ≤ 50%, or (c) hold only if open profit ≥ 1R
```
**[Fact]** Overnight and weekend gaps are a large share of Indian equity moves for stocks with
results or global exposure. Gap risk is why stops are not guaranteed.

### 7. Time stops and stale trades
`if bars_since_entry ≥ N and max_favourable_excursion < 1R: exit` (N ≈ 3 for intraday 15-min
bars ×4, 5–10 days swing, 6–8 weeks positional). Capital tied in dead trades has an opportunity cost.

### 8. Re-entry rule
After a stop-out, re-enter only on a **new** valid trigger (for example, a reclaim of the
breakout level with volume). Allow at most 2 attempts per setup per instrument per week.

### 9. MAE/MFE analysis (tuning stops and targets with data)
```
MAE = max adverse excursion (in R) during the trade ; MFE = max favourable excursion (in R)
winners_MAE_95pct → if most winners never go below −0.6R, a stop at −1R is wider than needed
losers_MFE        → if many losers first reached +1R, a breakeven/partial rule may help
```

### 10. Journal fields (minimum)
strategy_id, setup screenshot/link, regime snapshot, planned entry/stop/target, actual fills,
size, R result, MAE, MFE, holding time, rule violations (Y/N + which), emotion tag (optional).

## Formulas / examples (INR)
Swing trade: entry ₹1,000, stop ₹960 (1R = ₹40), 250 shares (risk ₹10,000).
- +1R (₹1,040): no action (breakeven too early chokes trades) **[Strategy]**.
- +1.5R (₹1,060): trail = chandelier 3 × ATR(₹15) below highest close ₹1,060 → ₹1,015 (+0.375R locked).
- Price peaks ₹1,120, trail ₹1,075; exit on close below → **+1.875R = +₹18,750** before costs.

## How to use it in trading/investing
- Encode each rule as a function of state (open profit in R, bars since entry, events) so the
  engine and the user's alerts behave the same way.
- Show the user the management plan at entry ("at +1.5R the stop moves to …"). Plans made
  before entry beat decisions made under stress.

## Common mistakes
- Moving the stop away when price nears it.
- Adding to losers (averaging down) in trading accounts.
- Taking profits early on winners and letting losers run (disposition effect;
  see [behavioural finance](../08-behaviour-and-compliance/behavioural-finance.md)).
- Changing the exit method mid-trade because of news or feelings.

## Sources
- Faith, C. *Way of the Turtle* (2007) — units, pyramiding at 0.5N, exits.
- Sweeney, J. *Maximum Adverse Excursion* (1997) — MAE/MFE analysis.
- LeBeau, C. & Lucas, D. *Technical Traders Guide to Computer Analysis of the Futures Market* (1992) — chandelier exit.
- Tharp, V. *Trade Your Way to Financial Freedom* — exits and position sizing.
- NSE — Order types and market protection: https://www.nseindia.com/

# Trading Psychology — Discipline, Process, Tilt, and Guard-Rails the Engine Enforces

## Summary
Most retail losses come from **behaviour, not from a lack of information**: over-trading after
losses, oversizing after wins, moving stops, holding losers, and abandoning a working system
during a normal drawdown. The biases themselves are listed in
[behavioural finance](behavioural-finance.md). This file covers the **practice side**: judging
**process instead of outcome**, the emotional cycle of a drawdown, **tilt** and how to stop it,
routines and journals, and, most important for Retcom, the **guard-rails the software should
enforce automatically**, because rules written in code beat willpower. **[Fact]** SEBI data:
~91% of individual F&O traders lost money in FY25, ~71% of intraday traders in FY23, and the
loss-makers kept trading.

## Detailed explanation

### 1. Process vs outcome
| | Good outcome | Bad outcome |
|---|---|---|
| **Good process** (rules followed, sized correctly) | Deserved win | **Bad luck: repeat** |
| **Bad process** (impulse, oversized, no stop) | **Dumb luck: dangerous** | Deserved loss |
A single trade's result says little; with an edge of 0.2R, about **45–55% of trades lose**.
Evaluate the trader on **rule adherence** and on expectancy over 30+ trades
([statistics](../17-quant/statistics-for-markets.md)).
```
discipline_score = trades_following_all_rules / total_trades      # target ≥ 90%
rule_violation_cost = Σ R(violating trades) − expected R had rules been followed
```

### 2. Common destructive patterns (and the measurable signature)
| Pattern | Signature in trade data | Counter-measure |
|---|---|---|
| Revenge trading / tilt | Trade frequency and size jump right after a loss | Cool-off timer after −2R day or 3 consecutive losses |
| Overconfidence after a streak | Size rises after 3+ wins | Fixed-fraction sizing; no manual size override |
| Moving the stop | Stop modified away from price | Server-side stops; edits only toward the price |
| Cutting winners early | MFE ≫ realised R for winners | Pre-set trailing rule; partial exit only by plan |
| Holding losers / averaging down | Losses > 1R without a gap; adds to losing positions | Hard stop + "no add below entry" rule |
| FOMO chasing | Entry far above the trigger (> 1 ATR) | Entry valid only within a band; else the idea expires |
| System hopping | Strategy changed after < 20 trades or during a normal drawdown | Lock the strategy until its review gate |
| Boredom trading | Trades outside defined setups, midday | Only setup IDs can be executed |
| Lottery behaviour | Far-OTM options, tiny premiums, many lots | Block or cap OTM option buys (≤ 0.25% risk) |

### 3. The drawdown cycle
Normal emotional sequence: confidence → doubt (first losses) → frustration (rule bending) →
fear/paralysis (missing the recovery trades) → relief. The **expected** drawdown and losing
streak from the Monte Carlo ([risk of ruin](../16-risk-and-portfolio/risk-of-ruin-and-drawdown-control.md))
should be shown **before** the user starts, e.g. "this strategy typically has 7–9 losses in a row
at some point in 200 trades and a 15–22% drawdown". Users who know what normal looks like
abandon systems less often **[Opinion]**.

### 4. Routines **[Strategy]**
- **Pre-market** (10 minutes): regime check, event calendar, open positions and stops, today's
  maximum loss, list of valid setups. No trading outside this list.
- **During**: execute only alerts that meet the rules; no chart-watching between alerts for
  swing traders.
- **Post-market**: journal (fields in [trade management](../16-risk-and-portfolio/trade-management.md)),
  tag rule violations and emotions, update the equity curve.
- **Weekly review**: discipline score, R distribution, MAE/MFE, one improvement to test (in paper).

### 5. Guard-rails the engine enforces (user protection)
```
daily_loss_limit      : intraday −1.5% / swing −2% of capital → lock new entries until next session
consecutive_losses ≥ 3: 30-minute (intraday) / 1-day (swing) cool-off; show a short checklist before unlock
max_trades_per_day    : intraday 4 ; options 3
size_override         : user cannot raise size above the computed quantity (can lower it)
stop_edit             : only toward price; widening requires cancelling the trade idea
loss streak drawdown  : at −10% from peak → size × 0.5 automatically (drawdown-control file)
F&O gate              : first 30 F&O trades in paper mode or ≤ 1 lot; repeated F&O losses (e.g. −20% of F&O capital in a quarter) → suggest pause + show SEBI loss statistics
late-night / weekend  : no new leveraged positions within 15 minutes of high-impact events
```
**[Fact]** These rules are design choices for Retcom, not regulations. They must be explained
to users in plain language, and the user can make them stricter but not looser beyond
platform maximums.

### 6. Language rules for the AI's messages **[Strategy]**
- Report outcomes in **R and process terms** ("−1R, rules followed") rather than ₹ emotion
  ("you lost ₹4,800!").
- Never use urgency ("buy now before it flies"), certainty ("sure-shot") or performance boasts.
  SEBI's finfluencer and advertisement rules also restrict these
  ([compliance](sebi-ra-ia-compliance.md)).
- After a big win, remind the user of the sizing rule. After a loss, remind them of the expected
  losing-streak range.

## Formulas / examples (INR)
User journal, 40 swing trades: 34 followed all rules (discipline 85%), net +6.2R; the 6 violating
trades (moved stops, oversized) produced −5.4R, against an expected −1.6R had stops been honoured →
**rule-violation cost = −3.8R ≈ −₹19,000** at ₹5,000 per R. The system had an edge; the violations
gave away ~38% of the gross result.

## How to use it in trading/investing
- Compute discipline score and violation cost monthly. Show them next to P&L.
- Turn repeated violation patterns into stricter personal limits (with the user's consent).

## Common mistakes
- Treating psychology as "mindset tips" instead of rules with measurable triggers.
- Judging a strategy by its last few trades.
- Allowing manual overrides "just this once".

## Sources
- Douglas, M. *Trading in the Zone* (2000) — probabilistic thinking, consistency.
- Steenbarger, B. *The Psychology of Trading* (2003) — routines, self-coaching.
- Kahneman, D. *Thinking, Fast and Slow* (2011); Duke, A. *Thinking in Bets* (2018) — process vs outcome ("resulting").
- Barber, B. & Odean, T. (2000), "Trading Is Hazardous to Your Wealth", *Journal of Finance* 55(2).
- SEBI — F&O study FY25 (Jul 2025) and intraday study (Jul 2024): https://www.sebi.gov.in/
- SEBI — Guidelines on finfluencer association and advertisements (Aug 2024 circular): https://www.sebi.gov.in/legal/circulars/

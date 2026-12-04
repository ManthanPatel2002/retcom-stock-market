# Option Strategy Selection, Adjustments and Risk Rules

## Summary
To pick an option strategy, match three forecasts: **direction** (up/down/flat), **volatility**
(IV likely to rise or fall, realised move large or small) and **time** (how fast). Then pick
strikes by **delta**, expiry by **days to expiry (DTE)**, and size by **maximum loss**.
**Option buying** has a low win rate and large winners; it needs direction plus speed, and
IV is the enemy. **Option selling** has a high win rate and small winners with fat-tail
losses; it needs range plus discipline, and gap risk is the enemy. The payoff table for each
structure is in [option strategies](../01-history-and-basics/option-strategies.md). The
executable recommendation rules are in the
[options playbook](../20-recommendation-playbooks/options-playbook.md).
**[Fact]** SEBI's FY25 study: about **91% of individual F&O traders lost money**. Every rule
below is about surviving that base rate.

## Detailed explanation

### 1. Strategy-selection matrix **[Strategy]**
| View ↓ / IV percentile → | Low (< 30) | Medium (30–70) | High (> 70) |
|---|---|---|---|
| Strong up, fast | Long call (Δ 0.5–0.6) | Bull call spread | Bull put spread (credit) |
| Mild up | Bull call spread / call calendar | Bull call spread | Bull put spread; covered call (if holding stock) |
| Flat / range | Calendar or long butterfly (cheap) | Iron butterfly / condor (small) | **Iron condor, short strangle with hedges** |
| Mild down | Bear put spread | Bear put spread | Bear call spread (credit) |
| Strong down, fast | Long put (Δ −0.5) | Bear put spread | Bear call spread; long put spread with financed wing |
| Big move, unknown direction | **Long straddle/strangle** | Long strangle only before a catalyst | Avoid buying; IV already prices the move |
| Hedge a stock portfolio | Protective put / index put | Put spread | Collar (sell call to fund put) |

### 2. Strike and expiry rules
```
long options : delta 0.40–0.60 ; DTE ≥ 2 × expected_holding_days ; avoid last 2 days unless event trade
debit spread : buy Δ 0.50–0.60, sell Δ 0.25–0.35 ; target debit ≤ 40% of width
credit spread: sell Δ 0.15–0.30 (≈ 1σ out), buy wing 1–2 strikes further ; credit ≥ 1/3 of width (monthly)
iron condor  : short strikes outside BOTH the 1σ expected move and the OI range (see OI file)
DTE choice   : monthly sellers 30–45 DTE entry ; weekly sellers 2–5 DTE ; buyers 15–45 DTE
```
**[Opinion]** Popular US research (e.g. tastytrade studies) reports that taking credit-spread
profits at ~50% of max and avoiding the last weeks improves risk-adjusted returns. This is
not verified for Nifty weeklies, so backtest it before use.

### 3. Exit rules (code-ready)
| Structure | Profit exit | Loss exit | Time exit |
|---|---|---|---|
| Long call/put | Premium +80–100%, or underlying target hit | Underlying stop hit **or** premium −40–50% | Close when DTE ≤ 1/3 of entry DTE if target not reached |
| Debit spread | 70–80% of max value | Debit −50% | Last 2 days |
| Credit spread / condor | 50% of credit | Loss = 2× credit received, **or** underlying closes beyond short strike | Exit by 1 day before expiry (weekly) / 21 DTE (monthly) [Strategy] |
| Short straddle/strangle (hedged) | 30–50% of credit | Combined premium +50–100% of credit; or spot beyond break-even | Before high-gamma final hours |
Prefer **underlying-based stops** (structure levels) for directional trades. Premium stops
get hit by IV noise and by bid-ask spreads.

### 4. Adjustment rules for short premium **[Strategy]**
```
trigger: |position_delta| > 0.30 × lots × lot_size   OR   spot within 0.5 × expected_move of a short strike
actions (pick the first that fits the risk budget):
  1. roll the untested side closer (collect more credit, reduce net delta)
  2. roll the tested spread out in time (only for a net credit)
  3. close the tested side; keep the untested side
  4. close everything — if loss ≥ max_loss_rule; never "adjust" to avoid taking a planned loss
never: convert a defined-risk position into an undefined-risk one to save it
```

### 5. Economics of buying vs selling
```
expectancy = p_win × avg_win − (1 − p_win) × avg_loss − costs
```
| Typical profile **[Opinion — illustrative]** | Win rate | Avg win / avg loss | Danger |
|---|---|---|---|
| OTM option buying | 20–35% | 3–5× | Theta, IV crush, long losing streaks |
| ATM debit spreads | 40–50% | 1.2–2× | Slow markets |
| Credit spreads / condors | 65–80% | 0.3–0.6× | Gaps; one loss = many wins |
| Naked short strangles | 80–90% | 0.1–0.3× | **Unlimited tail loss** (e.g. COVID gap, election-result day 4 Jun 2024) |

### 6. Expiry-day and event rules **[Fact + Strategy]**
- **[Fact]** On expiry day: extra 2% ELM on short index options; no calendar-spread margin
  benefit; stock options are physically settled if ITM (delivery obligation and STT on
  exercise). Expiring index contracts stop at 15:30.
- **[Strategy]** No new naked short options on expiry day. Close or hedge short stock options
  2 days before expiry to avoid delivery margins. Avoid long OTM options on expiry day
  unless they are sized as lottery tickets (≤ 0.25% of capital).
- Events (results, RBI, Budget, US CPI/Fed, elections, exit polls): either trade the event on
  purpose with defined risk, or keep short-gamma positions flat.

### 7. Margin and sizing
```
max_loss_defined = (width − credit) × lot_size × lots          # credit spreads
max_loss_debit   = debit × lot_size × lots
lots = floor( risk_budget_inr / max_loss_per_lot )
for undefined risk (naked): use stress loss = loss at ±(3 × daily_sd × √holding_days) move + IV +10 pts
also require: margin_used ≤ 50% of account (buffer for MTM and margin hikes)
```

## Formulas / examples (INR)
**Bull put spread on Nifty** (spot 25,000, 30 DTE, IV percentile 75): sell 24,500 PE @ ₹120
(Δ −0.22), buy 24,300 PE @ ₹75 → credit ₹45; width 200 → max loss ₹155 per unit =
**₹10,075 per lot** (65). Account ₹5,00,000, risk 1.5% = ₹7,500 → lots = floor(7,500 / 10,075) =
**0** → no trade. Use a narrower 100-point spread (credit ~₹25, max loss ₹75 → ₹4,875 per lot)
→ 1 lot. Exits: +50% of credit (buy back at ₹12.5), stop at loss 2× credit (spread value ₹75),
or spot closing below 24,600.

## How to use it in trading/investing
- The engine picks the strategy from the matrix, using the IV percentile, a trend/direction
  score and the event calendar. Then it applies the strike, DTE and exit tables, and sizes
  from max loss.
- Default to **defined-risk structures** for retail users. Show the payoff at expiry and the
  ±1σ/±2σ ₹ P&L today ([Greeks](option-greeks-in-depth.md)).

## Common mistakes
- Choosing strategy by premium size ("cheap" OTM calls) instead of by view and IV.
- Rolling losers forever (an adjustment that never takes the loss).
- Sizing short premium by margin instead of by stress loss.
- Ignoring costs: STT 0.15% on sold premium (from 1 Apr 2026) plus spreads can absorb a large
  share of credit-strategy profits ([taxes and costs](../01-history-and-basics/taxes-and-costs.md)).

## Sources
- SEBI — Study on F&O trading by individuals, FY25 (Jul 2025): https://www.sebi.gov.in/sebi_data/attachdocs/jul-2025/1751900271726.pdf
- SEBI circulars on index derivatives (1 Oct 2024) and expiry-day margins: https://www.sebi.gov.in/legal/circulars/oct-2024/measures-to-strengthen-equity-index-derivatives-framework-for-increased-investor-protection-and-market-stability_87208.html
- McMillan, L. *Options as a Strategic Investment* (5th ed.) — strategy selection, adjustments.
- Natenberg, S. *Option Volatility and Pricing* — volatility-based strategy choice.
- tastytrade research (managing winners at 50%, 45 DTE studies) — practitioner research, US data **[Opinion]**: https://www.tastylive.com/

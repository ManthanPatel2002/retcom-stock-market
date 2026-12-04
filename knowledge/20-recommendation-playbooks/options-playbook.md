# Options Playbook — Buying and Selling (index and stock options)

## Summary
Option ideas need four views at once: **direction, size of move, timing and implied
volatility**. The engine therefore builds every option idea in two steps: (1) a view on the
**underlying** (from the swing/intraday/event playbooks or a range view from OI and the expected
move), and (2) a **structure** chosen by IV percentile, days to expiry and events
([strategy selection](../14-derivatives/option-strategy-selection-and-risk.md)). Then it sizes by
**maximum loss** (defined risk) or **stress loss** (undefined risk), and manages with
underlying-based stops, time stops and adjustment rules. **[Fact]** About 91% of individual F&O
traders lost money in FY25 (SEBI). Retail defaults are therefore **defined-risk only**, small
size, and a mandatory risk disclosure.

## Detailed explanation

### 1. Eligibility (user and instrument)
```
user: F&O enabled, completed risk questionnaire, options capital ≤ 50% of trading capital; beginners: debit spreads only
instrument: Nifty / Sensex / Bank Nifty / liquid F&O stocks ; strike passes liquidity filter
            (spread ≤ 2% index / 5% stock of mid, OI ≥ 50 lots, volume ≥ 100 lots)   ([OI file](../14-derivatives/oi-and-option-chain-analysis.md))
no new positions: stock in F&O ban ; stock options within 2 days of expiry (physical settlement)
```

### 2. Decision table
| Underlying view source | IV percentile | Event in window? | Structure | DTE |
|---|---|---|---|---|
| Swing long (S1–S4) | < 50 | No | Long call Δ 0.5–0.6 or bull call spread | 20–45 |
| Swing long | ≥ 50 | No | Bull call spread or bull put spread | 20–45 |
| Swing short (index or F&O stock) | any | No | Bear put spread / bear call spread | 15–45 |
| Range (ADX < 20, inside OI range) | ≥ 60 | No | Iron condor beyond 1σ move and OI levels | 25–45 (monthly) or 3–5 (weekly, small size) |
| Results/event, implied move < 0.8× historical | < 40 | Yes (deliberate) | Long straddle/strangle; exit day after event | First expiry after event |
| Results/event, implied move > 1.3× historical | ≥ 70 | Yes (deliberate) | Iron fly/condor (defined risk) entered 1 day before | Same |
| Portfolio hedge | any | — | Nifty put spread (3–5% OTM) or collar | 30–90 |
| Intraday index momentum | any | Expiry day | Avoid buying OTM; ATM or ITM option ≤ 0.25% risk | Weekly |

### 3. Levels and exits
```
option_buy:  stop = underlying stop from the source setup (primary) ; premium stop −40–50% (backup)
             target = underlying target, or premium +80–100% ; time stop: exit when 1/3 of DTE remains without progress
debit_spread: exit at 70–80% of max value, or underlying stop, or 2 days before expiry
credit_spread / condor: take profit at 50% of credit ; stop at loss = 2 × credit or underlying close beyond short strike ;
             weekly: exit by the day before expiry ; monthly: exit at ~21 DTE
event_straddle: exit next session after the event regardless of P&L
adjustments: as in the strategy-selection file (never turn defined risk into undefined risk)
```

### 4. Sizing
```
defined risk : lots = floor(risk_budget / (max_loss_per_lot + costs_per_lot))
risk_budget  : option buying 0.25–0.5% of capital per idea ; credit structures 0.5–1% (max loss basis)
portfolio    : total option max-loss ≤ 5% of capital ; short-gamma exposure ≤ loss of 2% of capital on a 2σ daily move
               (P&L attribution, [Greeks](../14-derivatives/option-greeks-in-depth.md)) ; margin used ≤ 50%
if lots < 1 → no trade (do not round up)
```

### 5. Output additions (on top of the [framework](recommendation-framework.md) record)
legs (strike, type, expiry, side, lots, price), net debit/credit, max profit, max loss, break-evens,
payoff at expiry chart data, position Greeks (Δ₹, Θ/day, ν per IV point), IV and IV percentile,
expected move, P&L at ±1σ/±2σ today, margin needed, STT/cost estimate, physical-settlement warning
(stock options), SEBI F&O risk disclosure text.

## Formulas / examples (INR)
**Swing-long → structure**: stock futures-eligible, S2 breakout at ₹1,250, underlying stop ₹1,205,
target ₹1,340; IV percentile 62 → bull call spread: buy 1,260 CE @ ₹38, sell 1,340 CE @ ₹14, lot 500 →
debit ₹24 = ₹12,000/lot; max profit (80 − 24) × 500 = **₹28,000**; break-even ₹1,284. Capital ₹6,00,000,
risk 0.5% = ₹3,000 → lots = floor(3,000 / 12,000) = **0** → no trade. A narrower 1,260/1,300 spread (debit
~₹15 → ₹7,500/lot) still fails → **skip, or suggest the cash-equity version** of the setup. This is
the correct outcome: options are not a way to take more risk than the budget allows.

**Range condor (Nifty monthly)**: spot 25,000, 35 DTE, IV percentile 74, 1σ move ≈ 25,000 × 0.14 ×
√(35/365) ≈ 1,084; OI range 24,200–25,800. Sell 23,800 PE / 26,200 CE, buy 23,600 PE / 26,400 CE;
credit ≈ ₹42 (illustrative); width 200 → max loss ₹158 × 65 = **₹10,270/lot**; capital ₹15,00,000 at 1% →
1 lot. Exit at ₹21 credit left (+50%) or at loss ₹84 × 65 = ₹5,460.

## How to use it in trading/investing
- Every option idea is derived from an approved underlying or range strategy. No "standalone"
  option tips.
- Show max loss first, then the payoff. Block undefined-risk structures for retail accounts.

## Common mistakes
- Buying far-OTM weeklies as lottery tickets with large size.
- Selling options without a defined stop or hedge because "it usually expires worthless".
- Ignoring IV crush and expiry-day margin rules.
- Rounding lots up when the budget allows zero.

## Sources
- SEBI — F&O study FY25 (Jul 2025): https://www.sebi.gov.in/sebi_data/attachdocs/jul-2025/1751900271726.pdf
- SEBI circulars on index derivatives (Oct 2024) and position limits (2025): https://www.sebi.gov.in/legal/circulars/
- McMillan, L. *Options as a Strategic Investment*; Natenberg, S. *Option Volatility and Pricing*.
- Knowledge-base files linked above.

# Swing (2–20 days) and Positional (1–6 months) Playbook

## Summary
Swing and positional trades are the core of Retcom's equity trading ideas. Holding periods are
long enough that costs are small relative to the move, short enough that capital turns over, and
the strategies with the best published evidence (trend/momentum, breakouts with relative strength,
post-earnings drift) live here ([strategy comparison](../05-technical-analysis/strategy-comparison.md)).
Positions are **delivery (CNC)**, or futures for F&O stocks. MTF (margin funding) only with strict
limits. The playbook combines **stock selection** (RS, momentum, quality filter), a **regime gate**,
a **setup** on the daily (swing) or weekly (positional) chart, **multi-timeframe alignment**,
an **event filter** and **ATR/structure-based levels**.

## Detailed explanation

### 1. Universe and ranking (daily, after close)
```
universe: Nifty 500 (point-in-time), ADV ≥ ₹10 crore (swing) / ₹2 crore (positional, size-capped)
exclude : ASM/GSM stage ≥ 2, T2T, High red flags (earnings-quality file), pledge > 25%, F&O ban (for futures)
rank    : RS rating (breadth-and-RS file) ≥ 70 for longs (≤ 30 for shorts, F&O stocks only)
          sector RRG quadrant leading/improving for longs
positional extra: quality score in top half (factor file) ; price > 200-DMA
```

### 2. Regime gate (from the [framework](recommendation-framework.md))
| Regime | Swing longs | Positional longs | Shorts (futures) |
|---|---|---|---|
| Up + healthy breadth | Full size | Full size | No |
| Up + weak breadth (divergence) | Half size, large caps only | Half size | No |
| Range | Pullback/mean-reversion setups only | Only top-decile RS | Failed breakouts only |
| Down | No (except PEAD on large beats) | No; build a watchlist | Yes, half size |
| Stress (VIX > 25) | No | Staggered entries in quality names only | Small |

### 3. Setups (rules in [trading setups](../05-technical-analysis/trading-setups.md))
| ID | Setup | Timeframe stack | Typical hold |
|---|---|---|---|
| S1 | Trend pullback to EMA20/50 | Weekly → daily → 60-min | 5–15 days |
| S2 | Base breakout / 52-week-high breakout with volume | Weekly → daily | 10–40 days |
| S3 | VCP (volatility contraction) breakout | Daily | 10–40 days |
| S4 | PEAD after a strong results reaction ([results playbook](../19-events/results-season-playbook.md)) | Daily | 20–60 days |
| S5 | Failed breakdown / reclaim of a key level (bear trap) | Daily | 3–10 days |
| P1 | Stage-2 breakout (weekly close > rising 30-week SMA after base) | Monthly → weekly | 2–6 months |
| P2 | Momentum rotation (top 10–20 by vol-adjusted 6/12-month momentum) | Monthly | Rebalance monthly |
| P3 | Fundamental + technical combo (screen + S1/S2 trigger) | Weekly → daily | 3–12 months |
Alignment rule: higher-timeframe trend must be up (alignment ≥ +1, [MTF](../05-technical-analysis/multi-timeframe-analysis.md)).

### 4. Levels
```
entry  : buy-stop above trigger high (+0.1 ATR) or next-day open after close-confirmation
stop   : swing  = below setup structure low − 0.25 × ATR(14d), and within 1–3 × ATR(14d)
         positional = below base low / weekly swing low, within 1.5–3 × ATR(weekly)
targets: swing T1 = 2R (sell 1/3–1/2), rest trailed (chandelier 3×ATR or close < EMA20)
         positional: no fixed target; trail weekly close < 10-week EMA or 3×weekly ATR; partial at 3R optional
time   : swing exit if < +1R after 10 sessions ; positional review if flat after 8 weeks
```
Breakouts that close back inside the base within 3 sessions → exit (failed-break rule).

### 5. Event filter
Results within the holding window: swing trades are not opened 5 sessions before results (except
S4 after results). Positional trades held through results only with open profit ≥ 1R or at half size.
Ex-date: adjust stops ([adjustments](../19-events/corporate-action-adjustments.md)).

### 6. Sizing and portfolio limits
```
risk/trade: swing 0.5–1% ; positional 0.75–1.25% of equity capital
max positions: swing 5–8 ; positional 8–15
heat (sum of open risk) ≤ 6% ; sector ≤ 25% of capital ; single stock ≤ 20% (≤ 10% small caps)
MTF: only for large caps, leverage ≤ 1.5×, interest cost (~12–18% p.a. [Changes often]) included in expectancy
futures: also check margin + 2× daily ATR MTM buffer
```
Pyramiding rules: [trade management](../16-risk-and-portfolio/trade-management.md).

## Formulas / examples (INR)
**Positional P1 example**: capital ₹8,00,000, risk 1% = ₹8,000. Weekly: base ₹610–₹700 for 14
weeks; weekly close ₹712 on 2.3× volume; 30-week SMA ₹640 and rising; RS rating 86; sector improving;
Nifty above its 200-DMA (regime up). Entry Monday open ₹715. Stop below base low area / weekly swing low
₹668 (weekly ATR ₹24 → distance 47 = 1.96 ATR ✔). Qty = floor(8,000 / 48) = **166** (value ₹1.19 lakh =
15% ✔). Trail: weekly close < 10-week EMA. Results in 6 weeks: hold only if open profit ≥ ₹47/share.

**Swing S1 expectancy check**: backtest 2012–2024 on the Nifty 500, 410 trades, win 47%, avg win 1.9R,
avg loss 1.0R (after costs) → expectancy = 0.47 × 1.9 − 0.53 = **+0.36R** **[illustrative — our own
test still to be run]**.

## How to use it in trading/investing
- Publish ideas after the close (16:30–20:00 IST) with entry valid for the next 1–3 sessions.
- Each idea links to its setup ID, backtest stats and invalidation level. The monitor sends
  alerts on trigger, stop, T1 and trail changes.

## Common mistakes
- Buying breakouts in a down regime.
- Holding swing trades through results by accident.
- Ignoring RS: laggard stocks in good setups underperform.
- Positional trades without a trailing plan, which give back most of the open profit.

## Sources
- O'Neil, W. *How to Make Money in Stocks*; Minervini, M. *Trade Like a Stock Market Wizard* (2013); Weinstein, S. *Secrets for Profiting in Bull and Bear Markets* (1988).
- Jegadeesh & Titman (1993) — momentum; Bernard & Thomas (1989) — PEAD.
- SEBI — Margin Trading Facility framework: https://www.sebi.gov.in/legal/circulars/
- Knowledge-base files linked above.

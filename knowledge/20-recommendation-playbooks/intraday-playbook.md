# Intraday Playbook (equity cash and index/stock futures)

## Summary
Intraday trades open and close on the same day (MIS product, auto square-off around 15:15–15:20,
depending on the broker). This is the **hardest style for retail**. **[Fact]** SEBI's study found
about **71% of individual intraday cash traders lost money (FY23)**, and losses rose with trade
frequency. An edge must survive spreads, STT (0.025% on sells) and slippage, which together cost
about **0.06–0.15% per round trip** ([costs](../01-history-and-basics/taxes-and-costs.md)). This
playbook plugs into the shared [framework](recommendation-framework.md). It defines the
universe, regime, setups, levels, sizing, user-protection rules and output for intraday ideas.
**[Strategy]** All thresholds are starting values for backtesting.

## Detailed explanation

### 1. Universe (re-built each morning at 08:45)
```
F&O stocks + Nifty/Bank Nifty futures
ADV(20d) ≥ ₹50 crore ; median quoted spread ≤ 5 bps ; price ≥ ₹100
exclude: F&O ban list, ASM/GSM stage ≥ 1, results/board meeting today (unless results setup), ex-date today,
         stocks with price band ≤ 10% (circuit risk) for shorts
gappers list: |pre-open gap| ≥ 1.5% with pre-open volume ≥ 2× normal → separate "gap" bucket
```

### 2. Regime for the day
```
index_bias  = +1 if Nifty > its session VWAP (after 09:45) and > previous close (PDC)
              −1 if both below ; 0 otherwise  (recheck every 30 min)
vol_state   = India VIX percentile (framework) ; opening range width vs 20-day avg
day_type    = narrow IB / narrow CPR → trend-day watch ; wide → range-day watch   ([market profile](../05-technical-analysis/volume-and-market-profile.md))
event_state = RBI / CPI-day morning / US data at night / expiry day → "event mode": size × 0.5, no new trades in the last hour of expiry
```
Longs only if index_bias ≥ 0; shorts only if ≤ 0 (stock RS can override when |RS| is in the top decile).

### 3. Setups (rules in [trading setups](../05-technical-analysis/trading-setups.md) and [price action](../05-technical-analysis/price-action.md))
| ID | Setup | Best regime | Entry window |
|---|---|---|---|
| I1 | Opening-range breakout (15-min OR) | Trend day, aligned index | 09:30–11:00 |
| I2 | VWAP pullback in a trend | Trend day | 10:00–14:00 |
| I3 | PDH/PDL breakout or failed-break reversal | Any; failed breaks in range days | 09:30–14:30 |
| I4 | Gap-and-go / gap-fill (gappers bucket) | Gap with news/volume vs no news | 09:20–10:30 |
| I5 | Market-profile value-area rules (open outside VA, 80% rule) | Rotational days | 10:15–14:00 |
No new entries after **14:45**. All positions flat by **15:15** (own exit, before broker square-off).

### 4. Levels
```
stop   : structure (OR low / pullback low / reclaimed level)
         bounds: distance between 0.3% and 1.2% of price (large caps), else skip the trade
target : T1 = 1.5R (50%), T2 = 2.5R or next level (PDH, VAH, R1, round number); trail rest with 5-min swing / VWAP
time   : exit if not ≥ +0.5R within 45 minutes (time stop)
```

### 5. Sizing and user protection (enforced)
```
risk_per_trade = 0.25–0.5% of trading capital
qty = floor(risk_inr / (entry − stop + est_cost_per_share)) ; leverage cap: position ≤ 3× capital (MIS margins vary)
daily_loss_limit = −1.5% of capital or −3R → no more trades today
max_trades_per_day = 4 ; max 2 concurrent positions ; max 1 re-entry per setup
3 losing days in a row → next day size × 0.5
```
These rules follow [risk of ruin](../16-risk-and-portfolio/risk-of-ruin-and-drawdown-control.md)
and [trading psychology](../08-behaviour-and-compliance/trading-psychology.md).

### 6. Cost and evidence gate
Publish a setup only if its backtest **after costs and slippage** shows expectancy ≥ 0.1R over ≥
300 trades with walk-forward confirmation ([metrics](../17-quant/strategy-evaluation-metrics.md)).
Intraday edges decay fastest; re-validate quarterly.

## Formulas / examples (INR)
Capital ₹4,00,000, risk 0.4% = ₹1,600. 10:05: Nifty above VWAP (bias +1). Stock OR 09:15–09:30 =
₹1,488–₹1,502; RVOL 2.1. Buy-stop ₹1,503.5 (I1). Stop at OR midpoint ₹1,495 → risk ₹8.5 + cost ~₹0.9 →
qty = floor(1,600 / 9.4) = **170** (value ₹2.56 lakh ✔ < 3× capital). T1 = 1,503.5 + 12.75 = ₹1,516.25 (85 shares);
T2 = PDH ₹1,525 (≈ 2.5R). Time stop 10:50. Max loss ≈ ₹1,600.

Output record (abridged): `style=intraday, setup=I1, entry=1503.5 stop-limit (limit 1505), stop=1495,
targets=[(1516.25,50%),(1525,50%)], qty=170, risk_inr=1598, rr=1.5/2.5, valid_until=11:00 IST,
regime={bias:+1, vix_pct:42, day_type:trend-watch}, events=[]`.

## How to use it in trading/investing
- Show users the daily loss limit and trade count with every intraday idea.
- Default users with no track record to **paper mode** for intraday; switch to live only after
  30 paper trades with positive expectancy **[Strategy]**.

## Common mistakes
- Trading the first 5 minutes with market orders.
- Converting losing intraday trades into delivery ("investment").
- Over-trading after a loss (revenge trading).
- Using MIS leverage to the maximum.

## Sources
- SEBI — Analysis of intraday trading by individuals in equity cash segment (July 2024): https://www.sebi.gov.in/reports-and-statistics/research/jul-2024/
- SEBI — peak margin and intraday leverage framework (2020–21 circulars): https://www.sebi.gov.in/legal/circulars/
- Crabel, T. (1990) — opening range breakout; Dalton, J. *Mind Over Markets* — day types.
- Knowledge-base files linked above.

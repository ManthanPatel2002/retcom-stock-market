# Risk Management and Position Sizing

## Summary
Survival comes first: most trading accounts fail from **oversized positions and drawdowns**,
not from bad entries. Core rules: risk a **small fixed fraction of capital per trade**
(commonly **0.5–2%**), size the position from the **stop distance**, cap exposure per stock,
sector and in total, limit daily/weekly losses, and measure performance with expectancy,
drawdown and risk-adjusted returns. The **Kelly criterion** gives the theoretical optimal
fraction but is too aggressive in practice (use ¼–½ Kelly at most). SEBI data shows ~70%
of individual intraday cash traders and ~90% of F&O traders lose money — risk control is
not optional.

## Detailed explanation and formulas

### 1. Fixed-fractional position sizing (equity)
```
risk_amount   = capital × risk_pct                      # e.g., 1%
risk_per_share= entry − stop (+ expected slippage & costs per share)
qty           = floor(risk_amount / risk_per_share)
position_value= qty × entry
cap qty so that position_value ≤ capital × max_position_pct (e.g., 20%) and ≤ margin available
```
Example: capital ₹10,00,000, risk 1% = ₹10,000; entry ₹480, stop ₹461.10 → risk/share
₹18.90 → qty = **529 shares** (₹2,53,920 = 25.4% of capital) → above a 20% cap → reduce to
**416 shares** (₹1,99,680; actual risk ₹7,862).

### 2. ATR (volatility) sizing
```
qty = floor( capital × risk_pct / (m × ATR) )        # m = stop multiple
```
Turtle-style "unit": `unit = floor(0.01 × capital / (ATR × point_value))`.

### 3. F&O sizing
```
risk_per_lot = |entry − stop| × lot_size (futures) ; for long options: premium_at_risk × lot_size
lots = floor(risk_amount / risk_per_lot)    # if 0 → trade is too big for the account → skip
check: total_margin ≤ max_margin_utilisation × capital (e.g., 50%)
```
Example: Nifty futures, lot 65, stop 120 points → risk/lot ₹7,800. Capital ₹10 lakh at 1%
risk → ₹10,000 → **1 lot**.

### 4. Portfolio-level limits **[Strategy — typical values]**
| Limit | Typical |
|---|---|
| Risk per trade | 0.5–1% (beginners 0.25–0.5%) |
| Max position size | 10–20% of capital (small caps 5%) |
| Max sector exposure | 25–30% |
| Total open risk ("heat") | ≤ 5–6% of capital (sum of all open risk-to-stop) |
| Daily loss limit | 2–3% of capital → stop trading for the day |
| Max drawdown circuit | At −10–15% from peak: halve size; at −20%: pause and review |
| Correlation | Count highly correlated positions (ρ > 0.7) as one |

### 5. Kelly criterion
```
f* = W − (1 − W) / R      # W = win probability, R = avg_win / avg_loss
```
Example: W = 0.45, R = 2 → f* = 0.45 − 0.55/2 = **0.175** (17.5% of capital at risk per trade —
far too high in practice; half-Kelly 8.75% still very high; most professionals risk ≤ 2%).
**[Fact]** Estimation error in W and R makes full Kelly dangerous.

### 6. Performance and risk metrics (code-ready)
```
returns r_t (daily) ; rf_daily = rf_annual / 252
CAGR = (end_equity / start_equity) ** (252 / n_days) − 1
volatility_annual = stdev(r) × √252
Sharpe = (mean(r) − rf_daily) / stdev(r) × √252
Sortino = (mean(r) − rf_daily) / downside_dev × √252 ; downside_dev = sqrt(mean(min(r − rf_daily, 0)^2))
drawdown_t = equity_t / max(equity_0..t) − 1 ; max_drawdown = min(drawdown_t)
Calmar = CAGR / |max_drawdown|
win_rate = wins / trades ; profit_factor = gross_profit / gross_loss
expectancy_R = mean(R_multiple of each trade)
SQN (Van Tharp) = √N × mean(R) / stdev(R)
VaR_95 (historical, 1-day) = −percentile(r, 5) × portfolio_value
risk_of_ruin: estimate via Monte Carlo of trade R sequences
```

### 7. Drawdown recovery math
```
required_gain_to_recover = 1 / (1 − drawdown) − 1
```
| Drawdown | Gain needed |
|---|---|
| 10% | 11.1% |
| 20% | 25% |
| 33% | 50% |
| 50% | 100% |
| 75% | 300% |

### 8. Losing-streak probability
With win rate W, probability of at least one streak of L losses in N trades is high even for
good systems; e.g., W = 40% → chance of at least 8 losses in a row somewhere in 200 trades is
about **75%** (Monte Carlo estimate, 20,000 runs, independent trades). At 2% risk, 8 losses ≈
−15% drawdown; at 5% risk ≈ −34%.

## How to use it in trading/investing
- Every AI suggestion must output: entry, stop, target(s), suggested quantity for the user's
  capital and risk %, max loss in ₹, and margin needed.
- Enforce account-level limits in code (heat, daily loss, sector caps) before any order.
- Track R-multiples per strategy; disable strategies whose rolling expectancy turns negative
  (after enough trades, e.g., 30+).

## Common mistakes
- Sizing by conviction or by margin available instead of stop distance.
- Averaging down losing trades (martingale behaviour).
- Ignoring correlation (5 bank stocks = one big bet).
- Using leverage to "recover" losses quickly.

## Sources
- SEBI — Analysis of intraday trading by individuals in equity cash segment (July 2024, covers FY19–FY23): https://www.sebi.gov.in/sebi_data/attachdocs/jul-2024/1721818140715.pdf
- SEBI — F&O study FY25 (PDF): https://www.sebi.gov.in/sebi_data/attachdocs/jul-2025/1751900271726.pdf
- Kelly, J. L. (1956), "A New Interpretation of Information Rate", *Bell System Technical Journal* 35(4)
- Tharp, V. *Trade Your Way to Financial Freedom* — position sizing, SQN
- Faith, C. *Way of the Turtle* (2007) — ATR unit sizing
- Investopedia — Sharpe ratio: https://www.investopedia.com/terms/s/sharperatio.asp
- Investopedia — Kelly criterion: https://www.investopedia.com/articles/trading/04/091504.asp

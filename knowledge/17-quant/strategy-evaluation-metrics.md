# Strategy Evaluation Metrics — What to Measure, What "Good" Looks Like, Approval Gates

## Summary
No single number describes a strategy. A complete evaluation covers **edge** (expectancy,
profit factor), **risk-adjusted return** (Sharpe, Sortino, Calmar/MAR), **pain** (max drawdown,
time under water, losing streaks), **robustness** (out-of-sample, parameter stability,
regime split) and **practicality** (turnover, costs, capacity, exposure). Core formulas
(CAGR, Sharpe, Sortino, drawdown, Calmar, win rate, profit factor, expectancy, SQN, VaR) are in
[risk management](../05-technical-analysis/risk-management-position-sizing.md). This file adds
the remaining metrics, gives **interpretation ranges** and defines the **approval gates** a
strategy must pass before the engine can use it.

## Detailed explanation

### 1. Additional metrics (code-ready)
```
payoff_ratio       = avg_win / |avg_loss|
breakeven_win_rate = 1 / (1 + payoff_ratio)
expectancy_₹       = win_rate × avg_win − (1 − win_rate) × |avg_loss|   (after costs)
MAR ratio          = CAGR / |max_drawdown| over full history (Calmar usually uses last 36 months)
recovery_factor    = net_profit / |max_drawdown_₹|
ulcer_index        = sqrt(mean(drawdown_pct_t²))            # depth AND duration of drawdowns
UPI (Martin ratio) = (CAGR − r_f) / ulcer_index
time_under_water   = longest period between equity highs (days)
max_consecutive_losses, avg_trade_duration, exposure = % of time capital is in the market
tail_ratio         = |95th percentile return| / |5th percentile return|
information_ratio  = mean(r_strategy − r_benchmark) / stdev(r_strategy − r_benchmark) × √252
alpha, beta vs Nifty 500 TRI (see statistics file)
turnover (annual)  = Σ |trade value| / (2 × avg capital)
cost_drag          = gross_CAGR − net_CAGR
capacity           = capital at which slippage removes ~half the edge (from impact model)
```

### 2. Interpretation ranges **[Opinion — practitioner norms; depend on style]**
| Metric | Weak | Acceptable | Strong | Too good (suspect overfit/bug) |
|---|---|---|---|---|
| Expectancy (R/trade, after costs) | < 0.05 | 0.1–0.2 | 0.25–0.5 | > 1.0 with many trades |
| Profit factor | < 1.2 | 1.3–1.6 | 1.7–2.5 | > 3 (short-term systems) |
| Sharpe (annual, net) | < 0.5 | 0.7–1.0 | 1.0–1.5 | > 2.5 for daily-bar retail strategies |
| Sortino | < 0.7 | 1.0–1.5 | > 2 | — |
| MAR / Calmar | < 0.3 | 0.5–1.0 | > 1.0 | > 3 |
| Max drawdown (equity strategies) | > 35% | 15–25% | < 15% | < 5% with high return |
| Win rate (trend systems) | — | 30–45% | — | > 70% with payoff > 1.5 |
| Win rate (mean reversion) | — | 55–70% | — | > 85% (check tail losses) |
| SQN (≥ 100 trades) | < 1.6 | 2.0–2.5 | 3.0–5.0 | > 7 |
| Trades in sample | < 30 | 100+ | 300+ | — |

### 3. Benchmarks
Compare with: (a) buy-and-hold **Nifty 50 TRI / Nifty 500 TRI** over the same period,
(b) the same rule with **random entries** (same holding period and exposure), (c) cash
(91-day T-bill). A strategy that does not beat (b) has no timing edge, only market exposure.

### 4. Approval gates (engine policy) **[Strategy]**
```
Gate 1 – data: survivorship-free universe, adjusted prices, point-in-time fundamentals, costs + slippage model
Gate 2 – in-sample: expectancy_R ≥ 0.1, PF ≥ 1.3, N ≥ 100 trades, max DD ≤ 1.5 × target
Gate 3 – out-of-sample (walk-forward, ≥ 30% of history, untouched): expectancy_R ≥ 50% of in-sample, PF ≥ 1.2
Gate 4 – robustness: parameter plateau, works in ≥ 2 of 3 regimes or is regime-gated, PBO < 0.3,
         deflated Sharpe significant at 95% given number of variants tried
Gate 5 – Monte Carlo: 95th-pct max DD acceptable at the default risk per trade; P(ruin) < 1%
Gate 6 – paper/live shadow: ≥ 3 months or 30 trades; live expectancy within the backtest's 90% CI
Monitoring: rolling 30-trade expectancy < 0 or DD > 1.5 × backtest 95th pct → auto-pause
```
Details: [robustness testing](robustness-testing.md); risk of ruin:
[drawdown control](../16-risk-and-portfolio/risk-of-ruin-and-drawdown-control.md).

### 5. Reporting template (one per strategy version)
strategy_id + version, universe, period, costs model, N trades, win rate (Wilson CI), payoff,
expectancy R (CI), PF, CAGR, Sharpe (SE), Sortino, max DD, MAR, ulcer, time under water,
exposure, turnover, cost drag, benchmark comparison, regime table, parameter heat-map, OOS
results, Monte Carlo DD distribution, number of variants tried (for deflation), known failure modes.

## Formulas / examples (INR)
Strategy A: 240 trades, win rate 41%, avg win ₹9,800, avg loss ₹5,100 (after costs) → payoff 1.92,
breakeven win rate 34.2% ✔, expectancy ₹ = 0.41 × 9,800 − 0.59 × 5,100 = **₹1,009/trade**; with 1R ≈ ₹5,000 →
**0.20R**. Max DD ₹1,40,000 on ₹10,00,000 (14%), CAGR 18% → MAR ≈ 1.3. Passes Gate 2. Next: walk-forward.

## How to use it in trading/investing
- Store every evaluation in the results registry with version numbers. Users see the summary
  (expectancy, win rate with interval, typical drawdown), never just a total return.
- Rank strategies by risk-adjusted metrics plus robustness, not by CAGR.

## Common mistakes
- Optimising for win rate (often means tiny wins and big losses).
- Comparing Sharpe ratios across different periods or frequencies.
- Ignoring exposure (a strategy invested 30% of the time cannot be compared with buy-and-hold on CAGR alone).
- Presenting gross results.

## Sources
- Bacon, C. *Practical Portfolio Performance Measurement and Attribution* (2nd ed., 2008).
- Martin, P. & McCann, B. *The Investor's Guide to Fidelity Funds* (1989) — Ulcer Index.
- Young, T. (1991), "Calmar Ratio: A Smoother Tool", *Futures* magazine.
- Tharp, V. — SQN; Bailey, D. & López de Prado, M. (2014) — Deflated Sharpe Ratio, *J. Portfolio Management* 40(5).
- Pardo, R. *The Evaluation and Optimization of Trading Strategies* (2nd ed., 2008).
- NSE Indices — Total Return Index data: https://www.niftyindices.com/

---
name: backtest-run
description: Run and read walk-forward backtests on fixed splits with full Indian costs; apply the gates honestly.
user-invocable: false
---

# backtest-run

Group: global · Version: 1

## Knowledge (read only the needed sections; cite file#section in `knowledge_used`)
- `stock-market/knowledge/17-quant/robustness-testing.md`
- `stock-market/knowledge/17-quant/strategy-evaluation-metrics.md`
- `stock-market/knowledge/05-technical-analysis/evidence-and-backtesting.md`

## Procedure
1. `stock-market/bin/advisor strategy backtest --id <strategy> --walk-forward` [--version <v>] (fixed splits in `gates.toml`: develop 2020-07 → 2023-06, validate 2023-07 → 2024-11, test = the locked holdout from 2024-12, read once per strategy family with `--final`; it refuses a second look). The split starts in July 2020 because older charges are not in `rules.toml` ([Uncertain] in the knowledge base)..
2. Read: trades, expectancy R, profit factor, max drawdown, win rate, after charges and slippage; per-regime table; parameter plateau (±20%); PBO and deflated Sharpe; `synthetic` and `news_mode=proxy` labels; date coverage.
3. Gates (`advisor/defaults/gates.toml`, knowledge Gates 1–6): data · in-sample · out-of-sample · robustness · Monte Carlo · paper. A failed gate means fail. No re-running with tweaks until it passes (that is overfitting; the engine counts every variant).
4. Report pass / fail / inconclusive and the next experiment. Never describe a backtest as future profit.

Data rule: every number comes from a CLI output with a `snapshot_id`. If data is missing or stale, say so and lower confidence or skip.

---
id: ai.reinforcement-learning.rl-for-trading
title: Reinforcement Learning for Trading — Simulators, Reward Design, Transaction Costs, Risk Constraints (EXPERIMENTAL)
domain: artificial-intelligence
subdomain: reinforcement-learning
topics: [rl-trading, trading-simulator, reward-design, transaction-costs, risk-constraints, execution-rl, portfolio-rl, finrl, offline-rl]
markets: [IN, global]
asset_classes: [equity, index, options]
tech_stack: [gymnasium, stable-baselines3, finrl, pytorch]
doc_type: how-to
sources: [arxiv-2011.09607, book-sutton-barto, arxiv-2005.01643, arxiv-1705.10528, paper-almgren-chriss-2001, lib-finrl, paper-pbo-2017]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-12-12
version: 1.0.0
license: internal
reliability: medium
status: draft
agents: [coding-agents]
related: [rl-fundamentals.md, ../trading-systems/backtesting-engines-and-data.md, ../trading-systems/execution-costs-paper-and-live-safety.md, ../trading-systems/robustness-walk-forward-stress-monte-carlo.md, ../AGENT-INSTRUCTIONS.md]
tags: [experimental, gym-env, reward-shaping, differential-sharpe, drawdown-penalty, slippage, sim-to-real, overfitting]
---

# Reinforcement Learning for Trading (EXPERIMENTAL)

> **Status: experimental.** No RL approach is validated for Retcom. RL policies may run only in simulation and
> shadow/paper logs. They never bypass the risk engine and never place orders. Promotion requires the same gates as any
> strategy plus the user's approval (`../AGENT-INSTRUCTIONS.md` §4).

## Summary
RL can, in principle, learn sequential trading decisions (when to enter, how much, how to execute) while accounting for
costs. In practice, published trading-RL results are fragile: small datasets, simulators that ignore microstructure,
look-ahead in environment design, and heavy multiple testing. Many papers are workshop papers or preprints (e.g. FinRL
`arxiv-2011.09607` is a NeurIPS 2020 workshop paper describing a library). **Use RL only where the decision is
genuinely sequential and a supervised/rule baseline exists to beat.**

## Where RL fits (best to worst) **[Opinion]**
1. **Optimal execution** of a known parent order (slice over time to minimise cost vs arrival price) — well-defined
   reward, classical baseline (TWAP/VWAP, Almgren–Chriss `paper-almgren-chriss-2001`). Retcom has no live execution, so
   this is relevant only to paper-fill realism research.
2. **Position sizing / exit management** on top of rule entries (reward = after-cost P&L with drawdown penalty).
3. **Portfolio allocation** across a handful of strategies/agents (few, slow decisions → little data).
4. **End-to-end "learn to trade from prices"** — least promising; equivalent to forecasting with extra noise.

## Environment (simulator) design — the critical part
| Element | Requirement |
|---|---|
| Observation | Only information available at decision time (features with `as_of` < t); include position, cash, unrealised P&L, time to expiry/close. |
| Action space | Discrete (target position −1/0/+1, or sizes in lots) is easier and safer than continuous. Respect lot sizes, tick sizes, circuit limits, no overnight cash short. |
| Fills | Next-bar open or VWAP with slippage model; partial fills for illiquid names; no fills beyond circuit limits; same cost model as the backtester (STT, charges, GST, stamp duty, brokerage). |
| Episode | Walk-forward periods; random start dates within the training period only. |
| Constraints | Max position, max leverage, daily loss stop, drawdown stop — enforced by the environment (action masking) **and** later by the risk engine. |
| Reset/terminal | End of session for intraday; forced square-off at 15:20 IST-style rules for MIS-type positions **[Changes often — check broker rules]**. |

Reuse Retcom's cost model and fill rules (`sim/charges.py`, `sim/fills.py`) inside the environment so RL and
rule backtests are comparable.

## Reward design
- **Base:** change in portfolio value after costs: `r_t = ΔV_t − costs_t` (scaled, e.g. in R units or % of equity).
- **Risk adjustment options:** subtract `λ·drawdown_increment`, use a differential Sharpe ratio, or penalise variance
  `r_t − κ r_t²`.
- **Turnover penalty** to avoid churn that the cost model under-prices.
- **Avoid shaping that leaks the future** (e.g. rewarding "being long before a rise" using future bars).
- Sparse vs dense: dense per-step P&L is standard; terminal-only rewards learn slowly.

## Training and validation protocol
1. Fix train / validation / test periods before any run (same windows as strategy gates).
2. Baselines in the same environment: buy-and-hold, the rule strategy alone, random policy with the same turnover.
3. Train ≥ 5 seeds per configuration; report mean ± CI; count all configurations (multiple testing; PBO `paper-pbo-2017`).
4. Evaluate on the untouched test period once; then paper/shadow only.
5. Behaviour checks: turnover, average holding time, exposure by regime, action distribution near costs/limits.
6. Stress: higher costs (×1.5), slippage shocks, gap days, 2020-03-like episodes.

## Offline RL on our own logs
Retcom logs every recommendation, paper trade and veto — a future dataset for offline RL or contextual bandits
(choose among candidate actions). Behaviour-policy coverage is narrow (only actions the rules took), so offline RL must
be conservative (`arxiv-2005.01643`); a **contextual bandit** for sizing is a simpler first step.

## Python skeleton (Gymnasium-style environment, illustrative)
```python
import numpy as np
import gymnasium as gym  # optional dependency


class SingleAssetEnv(gym.Env):
    """Discrete target position {-1, 0, +1}; next-open fills; reward = after-cost return. Research only."""

    def __init__(self, features: np.ndarray, open_px: np.ndarray, cost_bps: float) -> None:
        self.X, self.px, self.cost = features, open_px, cost_bps / 1e4
        self.action_space = gym.spaces.Discrete(3)
        self.observation_space = gym.spaces.Box(
            -np.inf, np.inf, (features.shape[1] + 1,), np.float32
        )

    def reset(self, *, seed: int | None = None, options: dict | None = None):
        super().reset(seed=seed)
        self.t, self.pos = 0, 0
        return self._obs(), {}

    def step(self, action: int):
        target = action - 1
        trade_cost = abs(target - self.pos) * self.cost
        self.pos = target
        ret = (
            self.px[self.t + 2] / self.px[self.t + 1] - 1
        )  # decide after bar t, fill at open t+1, hold to open t+2
        reward = self.pos * ret - trade_cost
        self.t += 1
        done = self.t + 2 >= len(self.px)
        return self._obs(), float(reward), done, False, {}

    def _obs(self):
        return np.append(self.X[self.t], self.pos).astype(np.float32)
```
Gaps, lot sizes, short constraints and the full Indian cost model are omitted here and **must** be added before any
conclusion is drawn.

## Failure modes
Look-ahead in observations or fills; cost model weaker than reality; training on the test period; cherry-picked seeds;
continuous actions producing unrealistic fractional positions; policy that learns to hold through the training
bull market; no comparison with simple baselines.

## References
`arxiv-2011.09607` (FinRL, workshop paper), `book-sutton-barto`, `arxiv-2005.01643`, `arxiv-1705.10528`,
`paper-almgren-chriss-2001`, `paper-pbo-2017`, FinRL docs (`lib-finrl`, last release 2024-04-12 — check maintenance).

## Related
[RL fundamentals](rl-fundamentals.md) · [Backtesting engines](../trading-systems/backtesting-engines-and-data.md) ·
[Execution & safety](../trading-systems/execution-costs-paper-and-live-safety.md) · [Robustness](../trading-systems/robustness-walk-forward-stress-monte-carlo.md)

---
id: ai.reinforcement-learning.rl-fundamentals
title: Reinforcement Learning Fundamentals — MDPs, Value Functions, Q-Learning, DQN, Policy Gradients, PPO, A2C, SAC, TD3, DDPG, Offline and Constrained RL
domain: artificial-intelligence
subdomain: reinforcement-learning
topics: [markov-decision-process, value-function, q-learning, dqn, policy-gradient, ppo, a2c, sac, td3, ddpg, offline-rl, online-rl, constrained-rl]
markets: [global]
asset_classes: [multi]
tech_stack: [pytorch, gymnasium, stable-baselines3]
doc_type: concept
sources: [book-sutton-barto, arxiv-1312.5602, paper-dqn-nature-2015, arxiv-1707.06347, arxiv-1602.01783, arxiv-1801.01290, arxiv-1802.09477, arxiv-1509.02971, arxiv-2005.01643, arxiv-1705.10528]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2028-06-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents]
related: [rl-for-trading.md, ../foundations/linear-algebra-and-optimization.md, ../trading-systems/execution-costs-paper-and-live-safety.md]
tags: [mdp, bellman, td-learning, replay-buffer, actor-critic, entropy, clipping, off-policy, on-policy, cmdp, lagrangian]
---

# Reinforcement Learning Fundamentals

## Summary
Reinforcement learning (RL) learns a **policy** (state → action) that maximises cumulative **reward** through
interaction with an environment. It suits sequential decisions where actions change future states (execution of a
large order, inventory management). In trading, RL is **experimental**: rewards are noisy, data is limited and
non-stationary, and simulators are imperfect. Read `rl-for-trading.md` before using RL in Retcom.

## Markov Decision Process (MDP)
- Tuple (S, A, P, R, γ): states, actions, transition probabilities `P(s'|s,a)`, reward `R(s,a,s')`, discount γ ∈ [0,1).
- **Return** `G_t = Σ_k γ^k r_{t+k+1}`. **Policy** π(a|s). **State value** `V^π(s) = E[G_t | s]`, **action value**
  `Q^π(s,a) = E[G_t | s, a]`.
- **Bellman optimality:** `Q*(s,a) = E[r + γ max_a' Q*(s',a')]`.
- **Partial observability (POMDP):** markets are partially observed; the "state" is a feature vector (price history,
  positions, cash) — an approximation.

## Algorithm families
| Algorithm | Type | Actions | Key idea | Paper |
|---|---|---|---|---|
| **Q-learning** | Value-based, off-policy, tabular | Discrete | `Q ← Q + η(r + γ max Q(s',·) − Q(s,a))` | Sutton & Barto (`book-sutton-barto`) |
| **DQN** | Value-based, deep | Discrete | Neural Q-function + experience replay + target network | `arxiv-1312.5602`, `paper-dqn-nature-2015` |
| **REINFORCE / policy gradient** | Policy-based, on-policy | Any | `∇J = E[∇ log π(a|s) · (G − baseline)]` | `book-sutton-barto` |
| **A2C / A3C** | Actor-critic, on-policy | Any | Advantage `A = r + γV(s') − V(s)`; synchronous (A2C) or asynchronous (A3C) workers | `arxiv-1602.01783` |
| **PPO** | Actor-critic, on-policy | Any | Clipped probability-ratio objective limits policy updates; robust default | `arxiv-1707.06347` (preprint) |
| **DDPG** | Actor-critic, off-policy | Continuous | Deterministic policy + Q critic + replay | `arxiv-1509.02971` |
| **TD3** | Actor-critic, off-policy | Continuous | Twin critics (min), delayed policy updates, target smoothing → less overestimation | `arxiv-1802.09477` |
| **SAC** | Actor-critic, off-policy, max-entropy | Continuous | Maximise reward + entropy → exploration, stability | `arxiv-1801.01290` |

**Online RL** learns by interacting (needs a simulator for trading — never the live market). **Offline (batch) RL**
learns from a fixed dataset of past decisions (`arxiv-2005.01643`); it suffers from **distribution shift** — the
learned policy takes actions never seen in the data, whose values are extrapolated wrongly. Conservative methods
(CQL, IQL, behaviour regularisation) mitigate this.

**Constrained RL** (CMDP): maximise reward subject to `E[cost] ≤ c` (e.g. drawdown, leverage, turnover limits);
solved with Lagrangian methods or Constrained Policy Optimization (`arxiv-1705.10528`). In Retcom, hard risk limits are
enforced **outside** the agent by the risk engine regardless of what the policy wants **[Strategy]**.

## Practical issues
- **Sample efficiency:** model-free deep RL needs millions of steps; market history offers ~250 daily steps per year
  per instrument → simulators and synthetic data, which embed their own assumptions.
- **Reward hacking:** the agent exploits simulator flaws (e.g. fills at the close without slippage).
- **Non-stationarity:** the environment changes (regimes), violating the MDP assumption.
- **Variance across seeds:** report results over ≥ 5–10 seeds with confidence intervals.
- **Hyper-parameter sensitivity:** PPO/SAC defaults from robotics benchmarks rarely transfer.

## Libraries (optional, not installed)
Gymnasium (environment API), Stable-Baselines3 (PPO, A2C, SAC, TD3, DDPG, DQN implementations), FinRL (finance
environments on top, `../libraries/python-library-guide.md` — last PyPI release 2024-04, check maintenance). Verify
current versions and APIs before use.

## Evaluation
Out-of-sample backtest of the learned policy on later data with realistic costs; comparison with simple policies
(buy-and-hold, rule-based strategy, TWAP for execution); seed variance; behaviour audit (what does it actually do? does
it trade far more than the baseline?).

## References
`book-sutton-barto`, DQN (`arxiv-1312.5602`, `paper-dqn-nature-2015`), A3C/A2C (`arxiv-1602.01783`), PPO (`arxiv-1707.06347`),
DDPG (`arxiv-1509.02971`), TD3 (`arxiv-1802.09477`), SAC (`arxiv-1801.01290`), offline RL (`arxiv-2005.01643`), CPO (`arxiv-1705.10528`).

## Related
[RL for trading](rl-for-trading.md) · [Optimisation](../foundations/linear-algebra-and-optimization.md) · [Execution & safety](../trading-systems/execution-costs-paper-and-live-safety.md)

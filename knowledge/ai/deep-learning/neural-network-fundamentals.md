---
id: ai.deep-learning.neural-network-fundamentals
title: Neural Network Fundamentals — MLP, CNN, Training, Regularisation (for financial data)
domain: artificial-intelligence
subdomain: deep-learning
topics: [neural-networks, mlp, cnn, backpropagation, activation-functions, regularization, dropout, batch-normalization, early-stopping, pytorch]
markets: [global]
asset_classes: [multi]
tech_stack: [pytorch]
doc_type: concept
sources: [book-dlbook, arxiv-1412.6980, paper-dropout-2014, arxiv-1512.03385, lib-torch, paper-gu-kelly-xiu-2020]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2028-06-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents]
related: [sequence-models-and-transformers.md, deep-time-series-forecasting.md, ../machine-learning/tree-ensembles-and-boosting.md, ../machine-learning/validation-and-leakage.md]
tags: [deep-learning, backprop, relu, gelu, adam, weight-decay, dropout, seed, gpu, 1d-cnn]
---

# Neural Network Fundamentals

## Summary
A neural network is a stack of learned linear maps and non-linear activations trained by gradient descent on a loss.
**MLPs** model tabular features; **CNNs** detect local patterns (1-D convolutions over time windows). In finance, the
signal-to-noise ratio is low and samples are few and dependent, so neural nets overfit easily; they earn their
complexity only with large panels (many stocks × years), rich inputs (text, order books), or as parts of larger
systems (embeddings, LLMs). Always compare with GBDT and linear baselines on the same folds.

## Core concepts
- **Layer:** `h = φ(Wx + b)`; activation φ = ReLU, GELU, tanh. Depth adds representational power.
- **Loss:** MSE/Huber (regression), cross-entropy (classification), pinball/quantile loss (prediction intervals),
  negative log-likelihood (probabilistic forecasts), listwise ranking losses.
- **Backpropagation:** chain rule computes ∂loss/∂parameters; **optimizer** (SGD with momentum, Adam/AdamW
  `arxiv-1412.6980`) updates parameters.
- **Regularisation:** weight decay, dropout (`paper-dropout-2014`), early stopping on a later time block, small
  networks, data augmentation (careful in finance — no future-shifted augmentation), ensembling over seeds.
- **Normalisation:** batch norm / layer norm; input standardisation per fold.
- **Residual connections** (`arxiv-1512.03385`) make deep networks trainable.
- **CNN (1-D):** kernels slide over a time window of features (e.g. 60 days × 8 channels) and detect local shapes;
  dilated causal convolutions → TCN (next doc).

## Financial use cases and evidence
- **Cross-sectional return prediction with MLPs:** `paper-gu-kelly-xiu-2020` reports shallow neural nets among the best
  models on large US panels (thousands of stocks, decades). India's liquid universe is smaller and shorter → expect
  less benefit **[Opinion — test]**.
- **1-D CNN on price windows** for pattern classification: easy to overfit to noise; must beat a GBDT on engineered
  features of the same window.
- **Embedding layers** for categorical IDs (sector, stock) — risk of memorising stock identity; prefer characteristics.
- **Multi-task heads**: predict return, volatility and drawdown jointly (shared representation, better regularisation).

## Python implementation (PyTorch, reproducible training loop)
```python
import torch
from torch import nn


class MLP(nn.Module):
    def __init__(self, n_in: int, hidden: int = 64, p_drop: float = 0.2) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(n_in, hidden),
            nn.GELU(),
            nn.Dropout(p_drop),
            nn.Linear(hidden, hidden),
            nn.GELU(),
            nn.Dropout(p_drop),
            nn.Linear(hidden, 1),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x).squeeze(-1)


def train(
    model: nn.Module, train_dl, valid_dl, epochs: int = 200, patience: int = 15, seed: int = 7
) -> nn.Module:
    torch.manual_seed(seed)
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
    loss_fn = nn.HuberLoss()
    best, best_state, wait = float("inf"), None, 0
    for _ in range(epochs):
        model.train()
        for xb, yb in train_dl:
            opt.zero_grad()
            loss_fn(model(xb), yb).backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
        model.eval()
        with torch.no_grad():
            v = sum(loss_fn(model(xb), yb).item() for xb, yb in valid_dl) / max(len(valid_dl), 1)
        if v < best - 1e-6:
            best, best_state, wait = v, {k: t.clone() for k, t in model.state_dict().items()}, 0
        else:
            wait += 1
            if wait >= patience:
                break
    if best_state is not None:
        model.load_state_dict(best_state)
    return model
```
`valid_dl` must be a **later, purged** time block. Train 5–10 seeds and average (ensemble) — single-seed results are
noise. Log torch version and device; GPU kernels can be non-deterministic (`torch.use_deterministic_algorithms(True)`
where supported).

## Evaluation
Same as tabular models (rank IC, log loss, after-cost strategy metrics, per-fold), plus: variance across seeds,
learning curves (train vs validation), and sensitivity to input window length.

## Strengths / limitations / failure modes
- **Strengths:** flexible function class; handles raw sequences, text, images (chart screenshots are a poor input
  **[Opinion]**), multi-task and probabilistic outputs.
- **Limitations:** data hungry, many hyper-parameters, slower iteration, harder to explain, heavy dependency (torch).
- **Failure modes:** shuffled mini-batches mixing future into validation; normalising with full-sample stats; early
  stopping on the test block; reporting best seed; silent float32 precision issues on cumulative returns; exploding
  gradients without clipping.

## Alternatives
GBDT (default for tabular), linear models, GAMs. Use NNs when data size or modality demands them.

## Production notes
`torch` is a large dependency (CPU wheels ~hundreds of MB); keep it in a separate optional extra or a separate
research environment, not in the advisor runtime, until a model is approved **[Strategy]**.

## References
`book-dlbook`, `arxiv-1412.6980`, `paper-dropout-2014`, `arxiv-1512.03385`, `paper-gu-kelly-xiu-2020`, PyTorch docs (`lib-torch`, 2.15.0 checked 2026-12-12).

## Related
[Sequence models & transformers](sequence-models-and-transformers.md) · [Deep forecasting](deep-time-series-forecasting.md) ·
[Tree ensembles](../machine-learning/tree-ensembles-and-boosting.md) · [Validation](../machine-learning/validation-and-leakage.md)

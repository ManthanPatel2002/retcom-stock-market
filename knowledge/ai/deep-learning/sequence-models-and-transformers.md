---
id: ai.deep-learning.sequence-models-and-transformers
title: Sequence Models — RNN, LSTM, GRU, TCN, Attention and Transformers
domain: artificial-intelligence
subdomain: deep-learning
topics: [rnn, lstm, gru, tcn, attention, self-attention, transformers, positional-encoding, causal-masking]
markets: [global]
asset_classes: [multi]
tech_stack: [pytorch, transformers]
doc_type: concept
sources: [paper-lstm-1997, arxiv-1406.1078, arxiv-1803.01271, arxiv-1706.03762, arxiv-2205.13504, book-dlbook, lib-torch]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2028-06-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents]
related: [neural-network-fundamentals.md, deep-time-series-forecasting.md, ../llms/transformers-and-foundation-models.md, ../time-series/arima-family.md]
tags: [recurrent, gates, vanishing-gradient, dilated-convolution, receptive-field, qkv, multi-head, causal-mask]
---

# Sequence Models: RNN, LSTM, GRU, TCN, Attention, Transformers

## Summary
Sequence models process ordered data (price bars, order-book snapshots, tokens of text). **RNNs** keep a hidden state;
**LSTM/GRU** add gates to remember longer; **TCNs** use dilated causal convolutions; **attention/transformers** let
every position look at every earlier position directly. Transformers dominate language (and power every LLM). For
financial **numeric** time series their advantage over simple models is not established: a one-layer linear model
matched or beat several transformer forecasters on long-horizon benchmarks (`arxiv-2205.13504`). Treat sequence models
for price forecasting as **experimental**.

## Architectures
| Model | Mechanism | Strengths | Weaknesses |
|---|---|---|---|
| **RNN** | `h_t = φ(W h_{t−1} + U x_t)` | Simple, streaming | Vanishing/exploding gradients; short memory |
| **LSTM** (`paper-lstm-1997`) | Cell state + input/forget/output gates | Longer memory; robust baseline for sequences | Sequential (slow); many parameters |
| **GRU** (`arxiv-1406.1078`) | Update/reset gates, no separate cell | Fewer parameters than LSTM, similar results | Same sequential limits |
| **TCN** (`arxiv-1803.01271`) | Stacked dilated **causal** 1-D convolutions + residuals | Parallel training; long receptive field; stable gradients | Fixed receptive field; must be causal |
| **Attention** | `softmax(QKᵀ/√d) V` — weighted mix of values by query–key similarity | Direct long-range interactions; interpretable weights (with caution) | O(L²) in sequence length |
| **Transformer** (`arxiv-1706.03762`) | Multi-head self-attention + MLP blocks + residual + layer norm + positional encodings | Scales with data/compute; foundation of LLMs | Data-hungry; needs causal masking for forecasting; overfits small financial data |

## Key details that cause bugs
- **Causality:** in forecasting, position t may only attend to ≤ t (causal mask); TCN padding must be left-only. A
  bidirectional LSTM or unmasked encoder over the input window is fine only if the whole window precedes the decision
  time.
- **Windowing:** samples = sliding windows (e.g. last 60 sessions → next 5-day return). Adjacent windows overlap
  heavily → effective sample size is far smaller than the row count; purge/embargo between folds.
- **Normalisation per window or trailing**, never over the full series.
- **Positional/temporal encodings:** add calendar features (day-of-week, days-to-expiry) explicitly.
- **Multiple series:** a global model across stocks needs stock-agnostic inputs (returns, ranks) to avoid memorising tickers.

## Financial use cases
- Intraday sequences (1-minute bars, order-book snapshots) where data is plentiful — still research-grade **[Opinion]**.
- Volatility forecasting with LSTM on realised measures (compare with HAR/GARCH).
- Text: transformers (FinBERT, LLMs) for news and filings — the area where sequence models clearly help (see `../nlp/`).
- Learning embeddings of price windows for similarity search (analogues).

## Python (TCN block, causal)
```python
import torch
from torch import nn


class CausalConv1d(nn.Conv1d):
    def __init__(self, c_in: int, c_out: int, k: int, dilation: int) -> None:
        super().__init__(c_in, c_out, k, dilation=dilation)
        self.left_pad = (k - 1) * dilation

    def forward(self, x: torch.Tensor) -> torch.Tensor:  # x: (batch, channels, time)
        return super().forward(nn.functional.pad(x, (self.left_pad, 0)))


class TCNBlock(nn.Module):
    def __init__(self, c: int, k: int = 3, dilation: int = 1, p_drop: float = 0.1) -> None:
        super().__init__()
        self.conv1, self.conv2 = CausalConv1d(c, c, k, dilation), CausalConv1d(c, c, k, dilation)
        self.drop = nn.Dropout(p_drop)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        y = self.drop(torch.relu(self.conv1(x)))
        y = self.drop(torch.relu(self.conv2(y)))
        return torch.relu(x + y)  # residual
```
Test causality: perturb inputs at time t+1..T and assert outputs at ≤ t do not change.

## Evaluation
Against naive (persistence/zero), linear (`arxiv-2205.13504`-style DLinear), GBDT on lag features and the statistical
model (ARIMA/GARCH) — on the same walk-forward folds, after costs if used for trading.

## Failure modes
Look-ahead via non-causal layers; huge overlap → overconfident validation; models that learn the level of the series
(non-stationary input) and fail out of range; attention weights over-interpreted as explanations.

## Alternatives
Statistical models (ARIMA/GARCH/HAR) and GBDT on lagged features; deep forecasting architectures in
`deep-time-series-forecasting.md`; foundation forecasting models (experimental).

## References
`paper-lstm-1997`, `arxiv-1406.1078`, `arxiv-1803.01271`, `arxiv-1706.03762`, `arxiv-2205.13504`, `book-dlbook`.

## Related
[NN fundamentals](neural-network-fundamentals.md) · [Deep forecasting models](deep-time-series-forecasting.md) ·
[LLM transformers](../llms/transformers-and-foundation-models.md) · [ARIMA family](../time-series/arima-family.md)

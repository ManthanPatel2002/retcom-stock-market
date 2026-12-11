---
id: ai.deep-learning.representation-learning-autoencoders-gnn
title: Representation Learning — Autoencoders, Embeddings and Graph Neural Networks
domain: artificial-intelligence
subdomain: deep-learning
topics: [representation-learning, autoencoders, variational-autoencoders, embeddings, contrastive-learning, graph-neural-networks, gcn, gat, stock-graphs]
markets: [global, IN]
asset_classes: [equity, multi]
tech_stack: [pytorch, sentence-transformers]
doc_type: concept
sources: [paper-hinton-ae-2006, arxiv-1312.6114, arxiv-1609.02907, arxiv-1710.10903, arxiv-1908.10084, book-dlbook]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2028-06-12
version: 1.0.0
license: internal
reliability: medium
status: draft
agents: [coding-agents]
related: [neural-network-fundamentals.md, ../machine-learning/unsupervised-learning-and-anomaly-detection.md, ../rag/embeddings-and-vector-databases.md, ../nlp/information-extraction-ner-events.md]
tags: [autoencoder, vae, latent, embedding, gnn, gcn, gat, supply-chain-graph, knowledge-graph]
---

# Representation Learning: Autoencoders, Embeddings, Graph Neural Networks

## Summary
Representation learning turns raw inputs (price windows, text, relationships between companies) into compact vectors
that downstream models can use. **Text embeddings** are the most practically useful form for Retcom (RAG, news
similarity, deduplication). **Autoencoders** compress or denoise numeric data and flag anomalies via reconstruction
error. **Graph neural networks (GNNs)** learn over relationships (sector, supply chain, ownership, co-movement) — an
active research area with limited, mostly non-peer-validated evidence for returns; treat as experimental.

## Autoencoders
- Encoder `z = f(x)`, decoder `x̂ = g(z)`, trained to minimise reconstruction loss; bottleneck `dim(z) ≪ dim(x)`
  (`paper-hinton-ae-2006`). A linear autoencoder with MSE learns the PCA subspace.
- **Denoising AE:** corrupt input, reconstruct clean → robust features.
- **VAE** (`arxiv-1312.6114`): probabilistic latent space with KL regulariser; can generate synthetic scenarios — but
  synthetic market data must not be used to "prove" a strategy (it reproduces the model's assumptions).
- **Finance uses:** conditional autoencoder factor models (latent factors with characteristic-based loadings —
  research literature); anomaly detection on multivariate data-quality features; compressing option-surface grids
  into a few latent factors (level, skew, term).

## Embeddings
- **Text:** sentence-embedding models (`arxiv-1908.10084`, `lib-sentence-transformers`) map headlines/filings chunks to
  vectors → semantic search, clustering of news into events, near-duplicate detection. Covered in
  `../rag/embeddings-and-vector-databases.md`.
- **Entities:** learned stock embeddings from co-movement or co-mention (word2vec-style over news) → peer discovery.
  Must be trained on past data only and refreshed.
- **Contrastive / self-supervised** learning on price windows (augmentations such as scaling and noise) — research only;
  validate on a downstream task.

## Graph neural networks
- Nodes = companies; edges = relations (same sector, supplier–customer, promoter group, return correlation above a
  threshold, co-mention in news). Message passing: each node updates from neighbours.
- **GCN** (`arxiv-1609.02907`): normalised neighbourhood averaging; **GAT** (`arxiv-1710.10903`): attention weights per
  neighbour.
- **Possible uses:** spill-over of news (a supplier's result affects customers), contagion risk among promoter-group
  companies, sector-relative features.
- **Risks:** graph built with future information (correlations computed on the full sample; relationships only known
  later); small graphs (a few hundred liquid NSE stocks) → overfitting; hard to explain to users.
- **Simpler alternative first:** hand-built graph features (average news sentiment of a company's supply-chain
  neighbours, promoter-group pledge stress) fed into GBDT.

## Python (denoising autoencoder anomaly score)
```python
import torch
from torch import nn


class DenoisingAE(nn.Module):
    def __init__(self, n: int, k: int = 4, noise: float = 0.1) -> None:
        super().__init__()
        self.noise = noise
        self.enc = nn.Sequential(nn.Linear(n, 16), nn.GELU(), nn.Linear(16, k))
        self.dec = nn.Sequential(nn.Linear(k, 16), nn.GELU(), nn.Linear(16, n))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x_in = x + self.noise * torch.randn_like(x) if self.training else x
        return self.dec(self.enc(x_in))


def anomaly_score(model: DenoisingAE, x: torch.Tensor) -> torch.Tensor:
    model.eval()
    with torch.no_grad():
        return ((model(x) - x) ** 2).mean(dim=1)  # threshold chosen on a training-period quantile
```

## Evaluation
Downstream value (does the representation improve an OOS task vs raw features/PCA?), stability over refits, and for
anomaly detection precision on reviewed flags.

## Failure modes
Learning representations on the full sample; mistaking reconstruction error spikes on real events for data errors;
graph edges with hindsight; uninterpretable latent factors used for user-facing reasons.

## References
`paper-hinton-ae-2006`, `arxiv-1312.6114`, `arxiv-1609.02907`, `arxiv-1710.10903`, `arxiv-1908.10084`, `book-dlbook`.

## Related
[NN fundamentals](neural-network-fundamentals.md) · [Unsupervised/anomaly](../machine-learning/unsupervised-learning-and-anomaly-detection.md) ·
[Embeddings & vector DBs](../rag/embeddings-and-vector-databases.md) · [Entity extraction](../nlp/information-extraction-ner-events.md)

---
id: ai.foundations.linear-algebra-and-optimization
title: Linear Algebra and Optimization for Quant ML
domain: artificial-intelligence
subdomain: foundations
topics: [linear-algebra, matrices, eigen-decomposition, svd, least-squares, convex-optimization, gradient-descent, regularization]
markets: [global]
asset_classes: [multi]
tech_stack: [numpy, scipy]
doc_type: concept
sources: [book-strang, book-boyd-cvx, arxiv-1412.6980, lib-numpy, lib-scipy, paper-ledoit-wolf-2004]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2029-12-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents]
related: [statistics-and-hypothesis-testing.md, regression-and-econometrics.md, ../machine-learning/unsupervised-learning-and-anomaly-detection.md, ../quant-finance/portfolio-optimization-and-risk-models.md, ../../17-quant/statistics-for-markets.md]
tags: [matrix, covariance, pca, svd, condition-number, convex, sgd, adam, lagrangian]
---

# Linear Algebra and Optimization for Quant ML

## Summary
Almost every quant and ML method is linear algebra plus optimization: a **covariance matrix** (risk), a
**least-squares solve** (regression, hedge ratios), an **eigen/SVD decomposition** (PCA, factor models), and a
**minimization** (model training, portfolio weights). Knowing the numerical failure modes — ill-conditioned matrices,
non-convex losses, bad scaling — prevents silent wrong answers.

## Core concepts
| Concept | What it is | Where it appears in Retcom work |
|---|---|---|
| Vector / matrix | Returns of N stocks over T days = T×N matrix `R` | Feature matrices, return panels |
| Dot product | `w·r` = portfolio return | Portfolio P&L, linear models |
| Covariance `Σ = (1/(T−1)) Xᵀ X` (X demeaned) | N×N symmetric positive semi-definite | Risk, position sizing, portfolio optimisation |
| Eigen-decomposition `Σ = Q Λ Qᵀ` | Orthogonal directions of variance | PCA, market factor ("first PC ≈ market") |
| SVD `X = U S Vᵀ` | Stable decomposition of any matrix | PCA via SVD (preferred numerically), low-rank approximations, LoRA |
| Rank | Number of independent columns | Singular `Σ` when N ≥ T (more stocks than days) |
| Condition number `κ = λ_max/λ_min` | Sensitivity of a solve to noise | Unstable mean–variance weights, collinear features |
| Norms `‖w‖₁, ‖w‖₂` | Size of a vector | Lasso/ridge penalties, turnover limits |

**[Fact]** A sample covariance from T observations of N assets has rank ≤ min(N, T−1). With 500 stocks and 250
days it is singular, so inverting it (mean–variance optimisation) is impossible or explodes. Use shrinkage
(Ledoit–Wolf, `paper-ledoit-wolf-2004`), factor models, or more data.

## Mathematical foundations
- **Least squares:** `β̂ = argmin ‖y − Xβ‖²`. Solution of the normal equations `XᵀX β = Xᵀy`. Solve with QR or
  `numpy.linalg.lstsq` (SVD-based), **never** by forming `inv(XᵀX)` — squaring the condition number loses precision.
- **Ridge:** `β̂ = (XᵀX + λI)⁻¹ Xᵀy` — adding λ to every eigenvalue bounds κ; this is why ridge is stable with
  collinear features.
- **PCA:** eigenvectors of the covariance (or right singular vectors of the demeaned, usually standardised, X).
  Explained variance ratio = λ_k / Σλ.
- **Convex optimization:** a problem `min f(x) s.t. g_i(x) ≤ 0, Ax = b` with convex f, g_i has one global optimum.
  Mean–variance with linear constraints is a convex quadratic program. Lagrangian `L = f + Σ μ_i g_i + νᵀ(Ax−b)`;
  KKT conditions give optimality (`book-boyd-cvx`).
- **Gradient descent:** `θ ← θ − η ∇L(θ)`. Stochastic (mini-batch) variants train neural nets. **Adam** keeps
  running means of gradients and squared gradients for per-parameter step sizes (`arxiv-1412.6980`).
- **Non-convex** losses (neural nets, many trading objectives such as Sharpe of a rule's parameters) have many local
  optima — results depend on initialisation and seed; report variance across seeds.

## Financial use cases
1. Hedge ratio of stock vs index or pair leg: OLS `β` (see `regression-and-econometrics.md`).
2. Minimum-variance / risk-parity weights: quadratic programs (see `../quant-finance/portfolio-optimization-and-risk-models.md`).
3. Statistical factor model: top-k PCs of the return panel; residual returns for stat-arb.
4. Correlation clustering of stocks (sector peers) via eigenvectors / hierarchical clustering.
5. Fitting model parameters (GARCH, logistic regression) by maximum likelihood = numerical optimisation.

## Python implementation
```python
import numpy as np
import numpy.typing as npt


def ols_beta(y: npt.NDArray[np.float64], X: npt.NDArray[np.float64]) -> npt.NDArray[np.float64]:
    """Least squares via SVD; X must already contain an intercept column if wanted."""
    if X.shape[0] != y.shape[0] or X.shape[0] <= X.shape[1]:
        raise ValueError("need more rows than columns and matching lengths")
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    return beta


def pca(
    returns: npt.NDArray[np.float64], k: int
) -> tuple[npt.NDArray[np.float64], npt.NDArray[np.float64]]:
    """Return (components k×N, explained-variance ratio) of a T×N return matrix (no NaN)."""
    Z = (returns - returns.mean(axis=0)) / returns.std(axis=0, ddof=1)
    _, s, vt = np.linalg.svd(Z, full_matrices=False)
    var = s**2 / (Z.shape[0] - 1)
    return vt[:k], var[:k] / var.sum()


def condition_number(cov: npt.NDArray[np.float64]) -> float:
    eig = np.linalg.eigvalsh(cov)  # symmetric → eigvalsh (sorted, real)
    return float(eig[-1] / max(eig[0], 1e-18))
```
For constrained problems use `scipy.optimize.minimize` (SLSQP) for small cases or a convex solver for larger ones;
check the solver's `success` flag and constraint residuals every time.

## Integration in Retcom
- Research maths runs on `numpy` float64 arrays built from `polars` frames (`df.to_numpy()`); convert money outputs
  back to `Decimal` at the boundary (repo rule).
- Put reusable helpers in a pure module (no I/O) with unit tests: singular matrix, NaN rows, T ≤ N, constant column.

## Evaluation
- Check `κ` before inverting; log it. κ > 1e6 → treat results as unreliable.
- Reconstruct: `‖X − U S Vᵀ‖` ≈ 0; `Σ` symmetric and min eigenvalue ≥ −1e-10.
- Optimizer: converged flag, KKT residuals, compare with a closed-form case (e.g. 2-asset min-variance).

## Strengths, limitations, failure modes
- **Strength:** exact, fast, well understood; most baselines are linear.
- **Limitation:** linear structure only; covariance is unstable and regime dependent.
- **Failure modes:** inverting a near-singular matrix (weights of ±1000%); PCA on unscaled data (high-price or
  high-vol stocks dominate); NaN propagation; float32 accumulation errors in long sums; non-convex optimisation
  reported from one seed.

## Alternatives and when to choose
Shrinkage or factor covariance instead of sample covariance when N is large relative to T; robust PCA when outliers
dominate; convex solver (QP) instead of generic `minimize` for portfolio problems with many constraints.

## Best practices
Standardise features, use SVD/QR, regularise, test edge cases, keep dimensions explicit in names (`R_txn`).

## References
`book-strang`, `book-boyd-cvx`, `arxiv-1412.6980` (Adam), `paper-ledoit-wolf-2004`, NumPy/SciPy docs (`lib-numpy`, `lib-scipy`).

## Related
[Statistics](statistics-and-hypothesis-testing.md) · [Regression](regression-and-econometrics.md) ·
[PCA/clustering](../machine-learning/unsupervised-learning-and-anomaly-detection.md) ·
[Portfolio optimisation](../quant-finance/portfolio-optimization-and-risk-models.md) ·
[Statistics for markets](../../17-quant/statistics-for-markets.md)

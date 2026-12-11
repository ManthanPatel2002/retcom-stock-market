---
id: ai.foundations.probability-bayesian-and-information-theory
title: Probability, Bayesian Statistics and Information Theory for Markets
domain: artificial-intelligence
subdomain: foundations
topics: [probability, distributions, fat-tails, bayes-theorem, bayesian-inference, priors, shrinkage, entropy, kl-divergence, mutual-information, cross-entropy]
markets: [global]
asset_classes: [multi]
tech_stack: [numpy, scipy, pymc]
doc_type: concept
sources: [book-bda3, book-murphy-pml, book-cover-thomas, lib-pymc, lib-scipy]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2029-12-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents, performance-reviewer, financial-advisor]
related: [statistics-and-hypothesis-testing.md, ../machine-learning/regime-detection-hmm-and-bayesian.md, ../governance/explainability-calibration-uncertainty.md, ../../17-quant/statistics-for-markets.md]
tags: [bayes, posterior, beta-binomial, win-rate, kelly, entropy, kl, log-loss, information-gain]
---

# Probability, Bayesian Statistics and Information Theory for Markets

## Summary
Markets are noisy: every signal, win rate and forecast is an estimate with uncertainty. **Probability** gives the
language (distributions, conditional probability, expectation). **Bayesian statistics** updates beliefs with
evidence and naturally **shrinks** small-sample results toward a prior — the right tool for "this strategy won 9 of
12 trades". **Information theory** measures how much a feature tells you about a target (mutual information) and
defines the loss most classifiers minimise (cross-entropy / log loss).

## Core concepts
- **Random variable, distribution, expectation, variance.** Returns are random variables; their distribution is
  **fat-tailed** (kurtosis > 3) and **volatility-clustered**, not i.i.d. normal (see `../../17-quant/statistics-for-markets.md` §3).
- **Conditional probability** `P(A|B) = P(A∩B)/P(B)`; independence `P(A|B)=P(A)`.
- **Law of total expectation**, **conditional expectation** E[r_{t+1} | info_t] — what a forecast tries to estimate.
- **Bayes' theorem** `P(θ|D) = P(D|θ) P(θ) / P(D)`: posterior ∝ likelihood × prior.
- **Conjugate priors:** Beta prior + Binomial data → Beta posterior; Normal prior + Normal data (known variance) →
  Normal posterior.
- **Entropy** `H(X) = −Σ p log p`; **cross-entropy** `H(p,q) = −Σ p log q`; **KL divergence**
  `D_KL(p‖q) = Σ p log(p/q) ≥ 0`; **mutual information** `I(X;Y) = H(Y) − H(Y|X)` (`book-cover-thomas`).

## Mathematical foundations with finance examples
**Win-rate with shrinkage (Beta–Binomial).** Prior Beta(a, b) encodes "typical setups win ~45%" with weight a+b
pseudo-trades. After w wins in n trades: posterior Beta(a+w, b+n−w), mean `(a+w)/(a+b+n)`.
Example: prior Beta(9, 11) (45%, 20 pseudo-trades); strategy won 9 of 12 → posterior mean 18/32 = 56%, not 75%.
The 90% credible interval comes from `scipy.stats.beta.ppf([0.05, 0.95], a+w, b+n−w)`.

**Expected value of a trade** `E = p·avg_win − (1−p)·avg_loss` (in R multiples). Uncertainty in p propagates: use the
posterior of p, not the point estimate, when sizing (fractional Kelly on the lower credible bound is a conservative
**[Strategy]**).

**Normal–Normal shrinkage of a mean return.** Posterior mean = `(τ₀⁻²·μ₀ + n σ⁻²·x̄) / (τ₀⁻² + n σ⁻²)` — a precision-weighted
average. This is the idea behind James–Stein and Black–Litterman (see portfolio doc).

**Cross-entropy as a loss.** Logistic regression and neural classifiers minimise mean `−[y log p + (1−y) log(1−p)]`.
Log loss punishes confident wrong probabilities heavily — the right metric when the advisor shows a probability.

**Mutual information for feature screening.** `sklearn.feature_selection.mutual_info_classif` estimates I(feature;
label) non-parametrically; it captures non-linear dependence that correlation misses. Compute it **inside** training
folds only (leakage).

## Financial use cases
- Shrink per-agent and per-strategy win rates / expectancy before reweighting (Retcom already shrinks agent weights
  to equal when n < 30 — a frequentist cousin of this idea; see `docs/agents/ARCHITECTURE.md` §3).
- Calibrated confidence: convert a model score to a probability and evaluate with log loss/Brier (governance doc).
- Regime probabilities (HMM posteriors) instead of hard labels.
- Information content of a news-sentiment feature for next-day return sign (MI, ranked).

## Python implementation
```python
from scipy import stats


def win_rate_posterior(
    wins: int, n: int, prior_mean: float = 0.45, prior_weight: float = 20.0, ci: float = 0.90
) -> tuple[float, float, float]:
    """Beta-Binomial posterior mean and central credible interval for a win rate."""
    if n < 0 or not 0 <= wins <= n:
        raise ValueError("invalid counts")
    if not 0 < prior_mean < 1 or prior_weight <= 0:
        raise ValueError("invalid prior")
    a = prior_mean * prior_weight + wins
    b = (1 - prior_mean) * prior_weight + (n - wins)
    lo, hi = stats.beta.ppf([(1 - ci) / 2, (1 + ci) / 2], a, b)
    return a / (a + b), float(lo), float(hi)
```
Full Bayesian models (hierarchical win rates per agent × style, Bayesian regression) → PyMC (`lib-pymc`) with MCMC;
check convergence (R-hat ≈ 1.00, effective sample size) before using results.

## Integration in Retcom
- `performance-reviewer` and `advisor agents reweight`: report posterior intervals next to raw win rates; never rank
  by raw win rate on n < 30.
- Confidence score in recommendations is labelled "not a probability" today; if it is ever calibrated into a
  probability, it must pass the calibration checks in `../governance/explainability-calibration-uncertainty.md`.

## Evaluation
Posterior predictive checks (simulate data from the posterior and compare with observed); sensitivity to the prior
(report results under 2–3 priors); for probabilistic forecasts: log loss, Brier score, reliability diagram.

## Strengths, limitations, failure modes
- **Strengths:** honest uncertainty; good with small samples; combines prior knowledge with data.
- **Limitations:** results depend on the prior; MCMC is slow; models assume a fixed data-generating process.
- **Failure modes:** a strong prior hides real change; treating Normal tails as real (underestimates crash risk);
  multiplying probabilities of "independent" events that are correlated (all stocks fall together); MI estimated on
  the full sample (leak).

## Alternatives
Frequentist confidence intervals and bootstrap (statistics doc); empirical Bayes (estimate the prior from the
cross-section of strategies); conformal prediction for distribution-free intervals.

## References
`book-bda3`, `book-murphy-pml`, `book-cover-thomas`, PyMC docs (`lib-pymc`), SciPy stats.

## Related
[Statistics and testing](statistics-and-hypothesis-testing.md) · [Bayesian regime models](../machine-learning/regime-detection-hmm-and-bayesian.md) ·
[Calibration](../governance/explainability-calibration-uncertainty.md) · [Statistics for markets](../../17-quant/statistics-for-markets.md)

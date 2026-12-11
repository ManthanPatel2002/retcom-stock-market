---
id: ai.machine-learning.validation-and-leakage
title: Leakage-safe Validation — Walk-forward, Purged and Embargoed CV, Holdouts, Hyper-parameter Tuning
domain: artificial-intelligence
subdomain: machine-learning
topics: [data-leakage, look-ahead-bias, walk-forward, purged-cv, embargo, cpcv, holdout, hyperparameter-tuning, optuna, survivorship-bias]
markets: [IN, global]
asset_classes: [multi]
tech_stack: [scikit-learn, optuna, numpy]
doc_type: how-to
sources: [book-afml, paper-pbo-2017, paper-dsr-2014, lib-scikit-learn, doc-sklearn-tscv, lib-optuna]
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2028-06-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents, performance-reviewer]
related: [feature-engineering-and-selection.md, ../trading-systems/robustness-walk-forward-stress-monte-carlo.md, ../foundations/statistics-and-hypothesis-testing.md, ../../17-quant/robustness-testing.md, ../../05-technical-analysis/evidence-and-backtesting.md]
tags: [leakage, lookahead, tscv, purging, embargo, nested-cv, holdout-lock, trials]
---

# Leakage-safe Validation

## Summary
Random K-fold cross-validation is **wrong** for market data: it trains on the future and tests on the past, and
overlapping labels leak information between folds. Use **walk-forward** (expanding or rolling) splits for
time-series, **purged + embargoed** K-fold for overlapping labels, a **locked final holdout** used once, and
**nested** tuning so hyper-parameters never see the test fold. Retcom's backtester already implements a fixed
develop/validate/test split with a holdout lock (`docs/agents/ARCHITECTURE.md` §5.4); ML models must follow the same
discipline.

## Sources of leakage (checklist)
| Leak | Example | Fix |
|---|---|---|
| Look-ahead in features | Using the day's close to decide at 09:30; fundamentals before filing | Decision timestamp per row; feature `as_of` < decision time. |
| Label overlap | 20-day forward labels on daily rows → neighbours share 19 days | Purge training rows whose label window overlaps the test window; embargo after. |
| Preprocessing on full data | Scaler/PCA/feature selection fit on all rows | `Pipeline` fitted inside each fold. |
| Survivorship | Universe = today's Nifty 500 | Point-in-time membership (Retcom gap: Gate 1 not met until membership files exist). |
| Corporate actions | Unadjusted split day → fake −50% | Adjusted series; test on known split dates. |
| Target encoding | Category mean target computed on all data | Out-of-fold encoding (CatBoost does ordered encoding). |
| Hyper-parameter / model selection on test | Pick the best of 200 runs by test score | Nested CV; locked holdout; count trials and deflate. |
| Data revisions | Macro data revised later | Use first-release (vintage) values. |
| Timezone/calendar | UTC vs IST date shift; US close aligned to the same Indian date | Align on exchange sessions with explicit time zones. |
| Duplicate news | Same story re-published later | Dedup by first-seen time (news pipeline `dedup.py`). |

## Split schemes
1. **Walk-forward (expanding):** train [t0, t_k), test [t_k, t_{k+1}), roll forward. Mirrors live use. scikit-learn
   `TimeSeriesSplit(n_splits, gap=...)` gives expanding splits with a gap.
2. **Rolling window:** fixed-length train window — adapts faster to regime change, less data.
3. **Purged K-fold** (`book-afml`): K contiguous folds; remove from training any sample whose label interval
   [t_i, t_i + h] overlaps the test fold's time span (**purge**), and drop a further buffer after the test fold
   (**embargo**, e.g. 1% of samples or ≥ h days).
4. **Combinatorial purged CV (CPCV):** many train/test path combinations → a distribution of OOS performance; also the
   basis of PBO (`paper-pbo-2017`).
5. **Final holdout:** the last segment, locked, used once per model family (Retcom holdout lock — one read per
   strategy family).

## Python: purged walk-forward splitter
```python
from collections.abc import Iterator
import numpy as np
import numpy.typing as npt


def purged_walk_forward(
    t_start: npt.NDArray[np.datetime64],
    t_end: npt.NDArray[np.datetime64],
    n_splits: int,
    embargo: np.timedelta64,
) -> Iterator[tuple[npt.NDArray[np.int64], npt.NDArray[np.int64]]]:
    """Rows sorted by t_start. t_end = end of each row's label window. Yields (train_idx, test_idx)."""
    n = t_start.size
    if n_splits < 2 or n < 2 * n_splits:
        raise ValueError("not enough rows for the requested splits")
    bounds = np.linspace(0, n, n_splits + 1, dtype=np.int64)
    for k in range(1, n_splits):
        test = np.arange(bounds[k], bounds[k + 1])
        test_lo = t_start[test[0]]
        # purge: train rows must finish their label window before the test period begins
        train = np.flatnonzero((t_start < test_lo) & (t_end < test_lo - embargo))
        yield train, test
```
(Expanding train window; the embargo is applied before the test start because training data is only in the past.
For K-fold with training data after the test fold, also drop rows starting within `embargo` after the test end.)

## Hyper-parameter tuning without fooling yourself
- **Nested:** outer walk-forward for evaluation; inner purged CV on the training part for tuning.
- **Optuna** (`lib-optuna`, optional dependency): TPE sampler + pruning; store every trial (params, score) — the number
  of trials feeds the deflated Sharpe / PBO.
- Prefer **plateaus**: choose parameters in a region where neighbours also work (±20% parameter plateau = Retcom Gate 4).
- Fix the evaluation metric before tuning (e.g. OOS rank IC or expectancy after costs), not after.

## What to report
OOS metric per fold (not only the average), its std, the worst fold, performance by regime/year, number of trials,
deflated Sharpe or PBO, and the comparison with baselines on the same folds.

## Failure modes
Choosing the split after seeing results; re-using the holdout ("just one more look"); tuning on the walk-forward test
folds and reporting them as OOS; too few test periods (one bull market); different universes in train and test.

## Integration in Retcom
Use the same fixed windows as the strategy gates (develop 2020-07-01 → 2023-06-30, validate → 2024-11-30, test =
locked holdout) so ML filters and rule strategies are comparable. Long-horizon labels (≥ 1 year) need ≥ 1-year purge;
the current develop window is too short for that (known limitation in `docs/agents/ARCHITECTURE.md` §5.4).

## References
`book-afml` (purging, embargo, CPCV), `paper-pbo-2017`, `paper-dsr-2014`, scikit-learn `TimeSeriesSplit`, Optuna docs.

## Related
[Features](feature-engineering-and-selection.md) · [Robustness](../trading-systems/robustness-walk-forward-stress-monte-carlo.md) ·
[Hypothesis tests](../foundations/statistics-and-hypothesis-testing.md) · [Robustness testing](../../17-quant/robustness-testing.md) · [Evidence & backtesting](../../05-technical-analysis/evidence-and-backtesting.md)

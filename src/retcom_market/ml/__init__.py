"""Research-only ML foundation (Milestone E, docs/ML_FOUNDATION.md).

Knowledge: 25-ai-ml/ml-for-markets.md §2-6 (point-in-time features with a recorded version;
labels net of costs, triple barrier; walk-forward and purged / embargoed splits; baselines;
precision / recall / F1 / AUC / log-loss / Brier / reliability / IC; PSI drift) and
17-quant/robustness-testing.md (purging, embargo).

Nothing here trains a production model, places an order or feeds the live advisor. A model
artifact is JSON (never pickle) with a sha256, and its status can only be ``research``.
"""

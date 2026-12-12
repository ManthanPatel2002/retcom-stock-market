"""Experiment manifest: everything needed to repeat an evaluation, with a content id."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from retcom_market import lineage as lin

EXPERIMENT_VERSION = "ml-experiment.v1"
REQUIRED = (
    "dataset",
    "universe",
    "feature_set",
    "label",
    "splits",
    "seed",
    "baselines",
    "metrics",
    "leakage",
)


def manifest(
    *,
    dataset: Mapping[str, Any],
    universe: Mapping[str, Any],
    feature_set: Mapping[str, Any],
    label: Mapping[str, Any],
    splits: Mapping[str, Any],
    seed: int,
    baselines: Mapping[str, Any],
    metrics: Mapping[str, Any],
    leakage: Mapping[str, list[str]],
    code: Mapping[str, Any] | None = None,
    env: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """``leakage``: problems per check (all must be empty for ``trustworthy``)."""
    body: dict[str, Any] = {
        "schema_version": EXPERIMENT_VERSION,
        "dataset": dict(dataset),
        "universe": dict(universe),
        "feature_set": dict(feature_set),
        "label": dict(label),
        "splits": dict(splits),
        "seed": seed,
        "baselines": dict(baselines),
        "metrics": dict(metrics),
        "leakage": {k: list(v) for k, v in leakage.items()},
        "code": dict(code) if code is not None else lin.code_revision(),
        "environment": dict(env) if env is not None else lin.environment(),
    }
    gaps = []
    if not dataset.get("snapshot"):
        gaps.append("bars not pinned to a dataset snapshot")
    if universe.get("survivorship_biased", True):
        gaps.append("universe is survivorship-biased")
    if any(body["leakage"].values()):
        gaps.append("leakage checks failed")
    body["trustworthy"] = not gaps
    body["gaps"] = gaps
    body["id"] = lin.digest({k: v for k, v in body.items() if k not in ("code", "environment")})
    return body

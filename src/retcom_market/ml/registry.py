"""Model registry: JSON artifacts only (never pickle), write-once, verified by sha256.

A registered model is always ``research``. There is no promotion here: using a model for
recommendations would be a strategy change, which only the user approves
(docs/STRATEGY_LIFECYCLE.md)."""

from __future__ import annotations

import json
import os
import re
import tempfile
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from retcom_market import lineage as lin

MODEL_VERSION = "model-artifact.v1"
NAME = re.compile(r"^[a-z][a-z0-9_]{1,40}$")
VERSION = re.compile(r"^[0-9]{1,6}$")
MAX_ARTIFACT = 8 * 1024 * 1024


class ModelRegistryError(ValueError):
    pass


class ModelRegistry:
    def __init__(self, root: Path) -> None:
        self.root = root

    def _path(self, name: str, version: str) -> Path:
        if not NAME.match(name) or not VERSION.match(version):
            raise ModelRegistryError("bad model name or version")
        return self.root / name / f"{version}.json"

    def register(
        self,
        name: str,
        version: str,
        *,
        params: Mapping[str, Any],
        feature_set: Mapping[str, Any],
        label: Mapping[str, Any],
        experiment_id: str,
        metrics: Mapping[str, Any],
        created_at: str,
    ) -> str:
        body = {
            "schema_version": MODEL_VERSION,
            "name": name,
            "version": version,
            "status": "research",
            "params": dict(params),
            "feature_set": dict(feature_set),
            "label": dict(label),
            "experiment_id": experiment_id,
            "metrics": dict(metrics),
        }
        try:
            blob = json.dumps(body, sort_keys=True, allow_nan=False)
        except (TypeError, ValueError) as e:
            raise ModelRegistryError(f"artifact is not plain JSON: {e}") from e
        sha = lin.digest(json.loads(blob))
        p = self._path(name, version)
        if p.exists():
            raise ModelRegistryError(f"{name} v{version} exists: a version is never replaced")
        p.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=".model-")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"sha256": sha, "created_at": created_at, "artifact": body}, f, indent=1)
        os.replace(tmp, p)
        return sha

    def load(self, name: str, version: str) -> dict[str, Any]:
        p = self._path(name, version)
        if p.stat().st_size > MAX_ARTIFACT:
            raise ModelRegistryError("artifact too large")
        raw = json.loads(p.read_text(encoding="utf-8"))
        body = raw.get("artifact") if isinstance(raw, dict) else None
        if not isinstance(body, dict) or raw.get("sha256") != lin.digest(body):
            raise ModelRegistryError(f"{name} v{version}: sha256 does not match (edited?)")
        if body.get("status") != "research":
            raise ModelRegistryError(f"{name} v{version}: only research models exist")
        return body

    def versions(self, name: str) -> list[str]:
        d = self.root / name
        return sorted((p.stem for p in d.glob("*.json")), key=int) if d.is_dir() else []

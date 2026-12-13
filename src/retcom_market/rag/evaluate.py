"""Retrieval evaluation on a golden question set, against a grep baseline (AC-6).

Golden file: JSON lines ``{"id", "q", "expect": [knowledge paths], "kinds": [...]}``. Evaluation is
at document level (a hit = an expected file among the top-k distinct documents). Metrics: recall@k,
MRR@10, nDCG@k with binary relevance. The baseline scores files the way the agents search today
(grep): Σ log(1 + lines containing the term)."""

from __future__ import annotations

import json
import math
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

_WORD = re.compile(r"[a-z0-9][a-z0-9&/+.\-]*[a-z0-9]|[a-z0-9]", re.IGNORECASE)
_STOP = frozenset(
    re.findall(
        r"\S+",
        "a an and are as at be by can do does for from how i in is it its me my of on or "
        "should the this to was what when where which who why will with you your vs versus "
        "about into than then there their they we our us use used using get give tell explain "
        "mean means meaning",
    )
)


class GoldenItem(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    id: str = Field(pattern=r"^[a-z0-9\-]{2,20}$")
    q: str = Field(min_length=3, max_length=500)
    expect: tuple[str, ...] = Field(min_length=1)
    kinds: tuple[str, ...] = ("knowledge",)
    style: str = "plain"  # plain | informal | keyword


def load_golden(path: Path) -> list[GoldenItem]:
    return [
        GoldenItem.model_validate_json(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("//")
    ]


def terms(text: str) -> list[str]:
    return [w.lower() for w in _WORD.findall(text) if w.lower() not in _STOP and len(w) > 1]


@dataclass(frozen=True)
class GrepIndex:
    """path -> lowercased lines of each knowledge file."""

    lines: dict[str, list[str]]

    @classmethod
    def build(cls, root: Path) -> GrepIndex:
        out: dict[str, list[str]] = {}
        for p in sorted(root.rglob("*.md")):
            rel = f"knowledge/{p.relative_to(root).as_posix()}"
            if p.name == "README.md":
                continue
            out[rel] = p.read_text(encoding="utf-8").lower().split("\n")
        return cls(out)

    def rank(self, q: str, k: int) -> list[str]:
        ts = sorted(set(terms(q)))
        scored = []
        for path, lines in self.lines.items():
            s = sum(math.log1p(sum(1 for ln in lines if t in ln)) for t in ts)
            if s > 0:
                scored.append((-s, path))
        return [p for _, p in sorted(scored)[:k]]


def _ndcg(ranked: Sequence[str], expect: set[str], k: int) -> float:
    dcg = sum(1 / math.log2(i + 2) for i, d in enumerate(ranked[:k]) if d in expect)
    ideal = sum(1 / math.log2(i + 2) for i in range(min(len(expect), k)))
    return dcg / ideal if ideal else 0.0


def metrics(rankings: Sequence[tuple[Sequence[str], set[str]]], k: int) -> dict[str, float]:
    n = len(rankings)
    if n == 0:
        return {"n": 0, "recall_at_k": 0.0, "mrr_at_10": 0.0, "ndcg_at_k": 0.0}
    rec = sum(1 for r, e in rankings if set(r[:k]) & e) / n
    mrr = 0.0
    for r, e in rankings:
        for i, d in enumerate(r[:10]):
            if d in e:
                mrr += 1 / (i + 1)
                break
    ndcg = sum(_ndcg(r, e, k) for r, e in rankings) / n
    return {
        "n": n,
        "recall_at_k": round(rec, 4),
        "mrr_at_10": round(mrr / n, 4),
        "ndcg_at_k": round(ndcg, 4),
    }


def evaluate(
    golden: Sequence[GoldenItem],
    systems: dict[str, Callable[[GoldenItem, int], list[str]]],
    k: int = 5,
) -> dict[str, Any]:
    """``systems`` map a name to a function returning ranked distinct document paths for a
    question."""
    report: dict[str, Any] = {"k": k, "systems": {}, "misses": {}}
    for name, fn in systems.items():
        runs = [(fn(g, max(k, 10)), set(g.expect)) for g in golden]
        report["systems"][name] = metrics(runs, k)
        by_style: dict[str, list[tuple[Sequence[str], set[str]]]] = {}
        for g, r in zip(golden, runs, strict=True):
            by_style.setdefault(g.style, []).append(r)
        report["systems"][name]["by_style"] = {
            s: metrics(v, k) for s, v in sorted(by_style.items())
        }
        report["misses"][name] = [
            g.id for g, (r, e) in zip(golden, runs, strict=True) if not set(r[:k]) & e
        ]
    return report


def dump(report: dict[str, Any]) -> str:
    return json.dumps(report, indent=1, sort_keys=True)

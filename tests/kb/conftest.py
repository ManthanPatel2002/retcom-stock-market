"""A tiny knowledge tree: README index, one older file, a source registry and two ai/ docs."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from pathlib import Path

import pytest

SOURCE = {
    "id": "arxiv-1706.03762",
    "title": "Attention Is All You Need",
    "authors": "Ashish Vaswani et al.",
    "publisher": "NeurIPS 2017 (peer-reviewed)",
    "url": "https://arxiv.org/abs/1706.03762",
    "source_type": "research-paper",
    "peer_review": "peer-reviewed",
    "published": "2017-06-12",
    "version": "arXiv latest",
    "retrieved": "2026-12-12",
    "verification": "arxiv-api-checked",
    "license": "arXiv",
    "reliability": "high",
    "topics": ["transformers"],
}

BASE_META: dict[str, str] = {
    "id": "ai.rag.sample",
    "title": "Sample: a RAG doc",
    "domain": "ai-engineering",
    "subdomain": "rag",
    "topics": "[rag, retrieval]",
    "markets": "[IN, global]",
    "asset_classes": "[multi]",
    "tech_stack": "[pgvector, postgresql]",
    "doc_type": "how-to",
    "sources": "[arxiv-1706.03762]",
    "created": "2026-12-12",
    "last_verified": "2026-12-12",
    "review_by": "2027-06-12",
    "version": "1.0.0",
    "license": "internal",
    "reliability": "high",
    "status": "draft",
    "agents": "[coding-agents]",
    "related": "[../README.md]",
    "tags": "[rrf, hybrid]",
}

BODY = """
# Sample

## Summary
Hybrid retrieval combines lexical and dense search. Second sentence here.

## Details
See [old doc](../../05-technical-analysis/old.md), [site](https://example.com), [top](#summary).
Cited: `arxiv-1706.03762`. Path: `../README.md`.

```python
# Not a heading
x = "[ignored](missing.md) `arxiv-9999.99999`"
```
"""

DocWriter = Callable[..., Path]


def front_matter(overrides: Mapping[str, str | None] | None = None) -> str:
    meta: dict[str, str | None] = {**BASE_META, **(overrides or {})}
    lines = [f"{k}: {v}" for k, v in meta.items() if v is not None]
    return "---\n" + "\n".join(lines) + "\n---\n"


@pytest.fixture
def kb_root(tmp_path: Path) -> Path:
    root = tmp_path / "knowledge"
    (root / "05-technical-analysis").mkdir(parents=True)
    (root / "ai" / "sources").mkdir(parents=True)
    (root / "ai" / "rag").mkdir(parents=True)
    (root / "README.md").write_text(
        "# Knowledge\n\n> Facts were last checked on **2026-12-05**.\n\n## 05 — Technical\n"
        "- [Old Doc](05-technical-analysis/old.md) — Old summary line. *Keywords:* alpha, beta\n",
        encoding="utf-8",
    )
    (root / "05-technical-analysis" / "old.md").write_text(
        "# Old Doc Heading\n\n## Summary\nOld text.\n\n### Part A\nMore.\n", encoding="utf-8"
    )
    registry = {"schema_version": "1.0", "sources": [SOURCE]}
    (root / "ai" / "sources" / "source-registry.json").write_text(
        json.dumps(registry), encoding="utf-8"
    )
    index_meta = {
        "id": "ai.meta.index",
        "subdomain": "index",
        "doc_type": "index",
        "domain": "meta",
        "related": "[rag/sample.md]",
        "sources": "[]",
    }
    (root / "ai" / "README.md").write_text(
        front_matter(index_meta) + "\n# Index\n\n## Summary\nThe index.\n", encoding="utf-8"
    )
    (root / "ai" / "rag" / "sample.md").write_text(front_matter() + BODY, encoding="utf-8")
    return root


@pytest.fixture
def write_doc(kb_root: Path) -> DocWriter:
    def _write(
        rel: str = "rag/other.md", overrides: dict[str, str | None] | None = None, body: str = BODY
    ) -> Path:
        path = kb_root / "ai" / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        defaults: dict[str, str | None] = {"id": "ai.rag.other"}
        path.write_text(front_matter({**defaults, **(overrides or {})}) + body, encoding="utf-8")
        return path

    return _write

"""``kb catalog``: records for ai/ docs and older files, determinism, duplicates, CLI."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pytest

from retcom_market.kb.catalog import CatalogError, build_catalog, summary_sentence, write_catalog
from retcom_market.kb.cli import main

from .conftest import DocWriter


def by_path(root: Path) -> dict[str, dict[str, object]]:
    return {str(r["path"]): r for r in build_catalog(root)}


def test_ai_record_comes_from_front_matter(kb_root: Path) -> None:
    rec = by_path(kb_root)["knowledge/ai/rag/sample.md"]
    text = (kb_root / "ai" / "rag" / "sample.md").read_text(encoding="utf-8")
    assert rec["id"] == "ai.rag.sample"
    assert rec["markets"] == ["IN", "global"]
    assert rec["has_front_matter"] is True
    assert rec["sha256"] == hashlib.sha256(text.encode("utf-8")).hexdigest()
    assert rec["description"] == "Hybrid retrieval combines lexical and dense search."
    assert rec["headings"] == ["Summary", "Details"]  # '# Not a heading' in code is skipped


def test_older_file_record_is_derived(kb_root: Path) -> None:
    records = by_path(kb_root)
    old = records["knowledge/05-technical-analysis/old.md"]
    assert old["id"] == "kb.05-technical-analysis.old"
    assert old["title"] == "Old Doc"
    assert old["description"] == "Old summary line."
    assert old["tags"] == ["alpha", "beta"]
    assert old["last_verified"] == "2026-12-05"
    assert old["has_front_matter"] is False
    assert old["status"] == "reviewed"
    assert old["headings"] == ["Summary", "Part A"]
    readme = records["knowledge/README.md"]
    assert readme["id"] == "kb.root.readme"
    assert readme["doc_type"] == "index"
    assert readme["domain"] == "meta"


def test_us_and_derivatives_folders_get_markets_and_assets(kb_root: Path) -> None:
    for folder in ("us", "14-derivatives"):
        (kb_root / folder).mkdir()
        (kb_root / folder / "x.md").write_text("# X\n", encoding="utf-8")
    records = by_path(kb_root)
    assert records["knowledge/us/x.md"]["markets"] == ["US"]
    assert records["knowledge/14-derivatives/x.md"]["asset_classes"] == [
        "options",
        "futures",
        "index",
    ]
    assert records["knowledge/14-derivatives/x.md"]["domain"] == "quantitative-finance"


def test_write_is_deterministic(kb_root: Path) -> None:
    out, count = write_catalog(kb_root)
    first = out.read_bytes()
    write_catalog(kb_root)
    assert out.read_bytes() == first
    payload = json.loads(first)
    assert count == payload["count"] == 4
    assert not (kb_root / "catalog.json.tmp").exists()


def test_duplicate_ids_raise(kb_root: Path, write_doc: DocWriter) -> None:
    write_doc(overrides={"id": "ai.rag.sample"})
    with pytest.raises(CatalogError, match=re.escape("duplicate id ai.rag.sample")):
        build_catalog(kb_root)


def test_bad_front_matter_raises(kb_root: Path) -> None:
    (kb_root / "ai" / "rag" / "bad.md").write_text("no front matter\n", encoding="utf-8")
    with pytest.raises(CatalogError, match=r"ai/rag/bad\.md"):
        build_catalog(kb_root)


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ("## Summary\nOne. Two.\n", "One."),
        ("## Summary\n\nLine one\nline two\n\nNext para.\n", "Line one line two"),
        ("# Title only\n", ""),
    ],
)
def test_summary_sentence(body: str, expected: str) -> None:
    assert summary_sentence(body) == expected


def test_summary_sentence_is_truncated() -> None:
    result = summary_sentence("## Summary\n" + "word " * 100 + "\n", limit=20)
    assert len(result) == 20
    assert result.endswith("…")


def test_cli_check_and_catalog(kb_root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--root", str(kb_root), "check"]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True
    assert main(["--root", str(kb_root), "catalog"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["records"] == 4
    assert (kb_root / "catalog.json").is_file()


def test_cli_catalog_refuses_on_errors(
    kb_root: Path, write_doc: DocWriter, capsys: pytest.CaptureFixture[str]
) -> None:
    write_doc(overrides={"domain": "finance"})
    assert main(["--root", str(kb_root), "catalog"]) == 1
    assert json.loads(capsys.readouterr().out)["ok"] is False
    assert not (kb_root / "catalog.json").exists()

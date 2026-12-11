"""``kb check``: schema, enums, sources, related paths, links, dates, registry, duplicates."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from retcom_market.kb.check import check_tree

from .conftest import BODY, SOURCE, DocWriter

TODAY = date(2026, 12, 12)


def messages(root: Path, today: date = TODAY) -> list[str]:
    return [f"{i.file}: {i.message}" for i in check_tree(root, today).errors]


def test_valid_tree_passes(kb_root: Path) -> None:
    report = check_tree(kb_root, TODAY)
    assert report.ok, report.errors
    assert report.files_checked == 2
    assert report.warnings == []
    assert report.to_json()["ok"] is True


@pytest.mark.parametrize(
    ("overrides", "fragment"),
    [
        ({"owner": "me"}, "unknown keys ['owner']"),
        ({"tags": None}, "missing keys ['tags']"),
        ({"domain": "finance"}, "domain: 'finance'"),
        ({"doc_type": "essay"}, "doc_type"),
        ({"reliability": "great"}, "reliability"),
        ({"status": "final"}, "status"),
        ({"license": "MIT"}, "license must be 'internal'"),
        ({"version": "1.0"}, "MAJOR.MINOR.PATCH"),
        ({"id": "rag.other"}, "ai.<subdomain>.<slug>"),
        ({"subdomain": "llms"}, "must equal its folder 'rag'"),
        ({"markets": "[IN, EU]"}, "markets: unknown value 'EU'"),
        ({"asset_classes": "[]"}, "asset_classes must not be empty"),
        ({"agents": "[robot]"}, "agents: unknown value 'robot'"),
        ({"topics": "[Not_Kebab]"}, "not kebab-case"),
        ({"tech_stack": "[PyTorch]"}, "must be lower case"),
        ({"sources": "[arxiv-0000.00000]"}, "unknown source id 'arxiv-0000.00000'"),
        ({"related": "[../missing.md]"}, "related: '../missing.md' does not exist"),
        ({"topics": "rag"}, "topics must be a list"),
        ({"title": "[a, b]"}, "title must be a single value"),
        ({"created": "12-12-2026"}, "created '12-12-2026' must be YYYY-MM-DD"),
        ({"created": "2026-12-13", "last_verified": "2026-12-13"}, "created is in the future"),
        ({"last_verified": "2026-12-01"}, "last_verified is before created"),
        ({"review_by": "2026-12-12"}, "review_by must be after last_verified"),
    ],
)
def test_front_matter_errors(
    kb_root: Path, write_doc: DocWriter, overrides: dict[str, str | None], fragment: str
) -> None:
    write_doc(overrides=overrides)
    errors = messages(kb_root)
    assert any(fragment in e for e in errors), errors
    assert all(e.startswith("ai/rag/other.md") for e in errors)


@pytest.mark.parametrize(
    ("extra", "fragment"),
    [
        ("[x](../nope.md)", "broken link '../nope.md'"),
        ("[x](../nope.md#part)", "broken link '../nope.md#part'"),
        ("`../../nope/file.md`", "broken path reference `../../nope/file.md`"),
        ("`paper-unknown-2020`", "cited source id `paper-unknown-2020`"),
    ],
)
def test_body_reference_errors(
    kb_root: Path, write_doc: DocWriter, extra: str, fragment: str
) -> None:
    write_doc(body=BODY + "\n" + extra + "\n")
    errors = messages(kb_root)
    assert any(fragment in e for e in errors), errors


def test_code_blocks_and_non_ids_are_not_checked(kb_root: Path, write_doc: DocWriter) -> None:
    body = BODY + "\nStatus values: `arxiv-api-checked`, `pypi-json-checked`.\n"
    write_doc(body=body)
    assert messages(kb_root) == []


def test_bad_front_matter_is_reported(kb_root: Path) -> None:
    (kb_root / "ai" / "rag" / "broken.md").write_text("# no front matter\n", encoding="utf-8")
    expected = "ai/rag/broken.md: front matter: file must start with a '---' line"
    assert messages(kb_root) == [expected]


def test_duplicate_ids_are_errors(kb_root: Path, write_doc: DocWriter) -> None:
    write_doc(overrides={"id": "ai.rag.sample"})
    errors = messages(kb_root)
    assert any("duplicate id ai.rag.sample" in e for e in errors), errors


def test_past_review_date_is_a_warning_only(kb_root: Path) -> None:
    report = check_tree(kb_root, date(2027, 7, 1))
    assert report.ok
    assert {w.message for w in report.warnings} == {"review_by 2027-06-12 has passed: re-verify"}


def _write_registry(root: Path, sources: object) -> None:
    path = root / "ai" / "sources" / "source-registry.json"
    path.write_text(json.dumps({"schema_version": "1.0", "sources": sources}), encoding="utf-8")


@pytest.mark.parametrize(
    ("sources", "fragment"),
    [
        ([SOURCE, SOURCE], "duplicate source id arxiv-1706.03762"),
        ([{**SOURCE, "doi": "x"}], "unknown keys ['doi']"),
        ([{k: v for k, v in SOURCE.items() if k != "url"}], "missing keys ['url']"),
        ([{**SOURCE, "retrieved": "today"}], "'retrieved' must be YYYY-MM-DD"),
        ([{**SOURCE, "title": ""}], "empty title"),
        (["not-an-object"], "record 0 is not an object"),
        ({"a": 1}, "must be an object with a 'sources' list"),
    ],
)
def test_registry_errors(kb_root: Path, sources: object, fragment: str) -> None:
    _write_registry(kb_root, sources)
    errors = messages(kb_root)
    assert any(fragment in e for e in errors), errors


def test_unreadable_registry_is_an_error(kb_root: Path) -> None:
    (kb_root / "ai" / "sources" / "source-registry.json").write_text("{", encoding="utf-8")
    errors = messages(kb_root)
    assert any("cannot read registry" in e for e in errors), errors


def test_missing_ai_directory(tmp_path: Path) -> None:
    assert messages(tmp_path) == ["ai: knowledge/ai directory not found"]

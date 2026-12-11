"""Restricted front-matter parser: valid blocks, and every malformed form is rejected."""

from __future__ import annotations

import pytest

from retcom_market.kb.frontmatter import FrontMatterError, has_front_matter, parse


def test_parses_scalars_lists_and_body() -> None:
    text = "---\ntitle: RAG: a guide\ntags: [a, b-c]\nsources: []\n---\n# Body\n"
    parsed = parse(text)
    assert parsed.meta == {"title": "RAG: a guide", "tags": ["a", "b-c"], "sources": []}
    assert parsed.body == "# Body\n"
    assert has_front_matter(text)


@pytest.mark.parametrize(
    ("text", "fragment"),
    [
        ("# no front matter\n", "must start"),
        ("---\ntitle: x\n", "closing"),
        ("---\ntitle: x\ntitle: y\n---\n", "duplicate"),
        ("---\nTitle: x\n---\n", "invalid key"),
        ("---\ntitle x\n---\n", "expected 'key: value'"),
        ("---\ntags: [a, b\n---\n", "end with ']'"),
        ("---\ntags: [a, , b]\n---\n", "empty list item"),
        ("---\ntitle:  \n---\n", "empty value"),
        ("---\n\n---\n", "expected 'key: value'"),
    ],
)
def test_malformed_front_matter_is_rejected(text: str, fragment: str) -> None:
    with pytest.raises(FrontMatterError, match=fragment):
        parse(text)


def test_has_front_matter_false_for_plain_markdown() -> None:
    assert not has_front_matter("# Title\n---\n")

"""RSS 2.0 / Atom connector. XML is parsed with defusedxml (no DTDs, no entity expansion)."""

from __future__ import annotations

from xml.etree.ElementTree import Element

from defusedxml import DefusedXmlException
from defusedxml.ElementTree import ParseError as XmlParseError
from defusedxml.ElementTree import fromstring
from pydantic import ValidationError

from retcom_market.news.connectors.base import (
    MAX_ENTRIES_PER_FEED,
    ParseError,
    ParseResult,
    RawEntry,
)

_ENTRY_TAGS = {"item", "entry"}
_DATE_TAGS = ("pubDate", "published", "updated", "date")


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _child_text(node: Element, name: str) -> str | None:
    for child in node:
        if _local(child.tag) == name and child.text and child.text.strip():
            return child.text.strip()
    return None


def _link(node: Element) -> str | None:
    for child in node:
        if _local(child.tag) != "link":
            continue
        href = child.attrib.get("href")
        if href and child.attrib.get("rel", "alternate") == "alternate":
            return href.strip()
        if child.text and child.text.strip():
            return child.text.strip()
    return None


def _entry(node: Element) -> RawEntry:
    link = _link(node)
    guid = _child_text(node, "guid") or _child_text(node, "id") or link
    summary = (
        _child_text(node, "description")
        or _child_text(node, "summary")
        or _child_text(node, "content")
        or ""
    )
    published = next((t for t in (_child_text(node, n) for n in _DATE_TAGS) if t), None)
    categories = tuple(
        c.text.strip() for c in node if _local(c.tag) == "category" and c.text and c.text.strip()
    )[:20]
    return RawEntry.model_validate(
        {
            "external_id": (guid or "")[:500],
            "title": _child_text(node, "title") or "",
            "link": link or "",
            "summary_html": summary[:100_000],
            "published_raw": published[:100] if published else None,
            "raw_categories": categories,
        }
    )


class RssConnector:
    def parse(self, body: bytes) -> ParseResult:
        try:
            root = fromstring(body, forbid_dtd=True, forbid_entities=True, forbid_external=True)
        except (XmlParseError, DefusedXmlException, ValueError) as exc:
            raise ParseError(type(exc).__name__) from exc
        if _local(root.tag) not in {"rss", "feed", "RDF"}:
            raise ParseError("not_a_feed")
        entries: list[RawEntry] = []
        invalid = 0
        for node in root.iter():
            if _local(node.tag) not in _ENTRY_TAGS:
                continue
            if len(entries) >= MAX_ENTRIES_PER_FEED:
                break
            try:
                entries.append(_entry(node))
            except ValidationError:
                invalid += 1
        return ParseResult(tuple(entries), invalid)

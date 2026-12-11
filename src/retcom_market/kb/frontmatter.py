"""Restricted front-matter parser for knowledge documents (no YAML dependency).

Format (``knowledge/ai/METADATA-SCHEMA.md``): the file starts with a ``---`` line, then one
``key: value`` per line (lists in flow form ``[a, b]``), then a closing ``---`` line. No nesting,
no multi-line values. Anything else is an error, so a malformed block is never half-read.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

FMValue = str | list[str]

_KEY = re.compile(r"^[a-z_]+$")


class FrontMatterError(ValueError):
    """The front matter is missing or malformed."""


@dataclass(frozen=True)
class Parsed:
    meta: dict[str, FMValue]
    body: str


def has_front_matter(text: str) -> bool:
    return text.startswith("---\n")


def parse(text: str) -> Parsed:
    lines = text.split("\n")
    if lines[0] != "---":
        raise FrontMatterError("file must start with a '---' line")
    meta: dict[str, FMValue] = {}
    # A final newline leaves an empty last item; it is not a blank front-matter line.
    content = lines[1:-1] if lines[-1] == "" else lines[1:]
    for line_no, line in enumerate(content, start=2):
        if line == "---":
            return Parsed(meta, "\n".join(lines[line_no:]))
        key, sep, raw = line.partition(": ")
        if not sep:
            raise FrontMatterError(f"line {line_no}: expected 'key: value'")
        if not _KEY.match(key):
            raise FrontMatterError(f"line {line_no}: invalid key {key!r}")
        if key in meta:
            raise FrontMatterError(f"line {line_no}: duplicate key {key!r}")
        meta[key] = _value(raw.strip(), line_no)
    raise FrontMatterError("closing '---' line not found")


def _value(raw: str, line_no: int) -> FMValue:
    if raw.startswith("["):
        if not raw.endswith("]"):
            raise FrontMatterError(f"line {line_no}: a list must be on one line and end with ']'")
        inner = raw[1:-1].strip()
        if not inner:
            return []
        items = [item.strip() for item in inner.split(",")]
        if any(not item for item in items):
            raise FrontMatterError(f"line {line_no}: empty list item")
        return items
    if not raw:
        raise FrontMatterError(f"line {line_no}: empty value")
    return raw

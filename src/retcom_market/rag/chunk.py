"""Normalisation, heading-aware chunking and injection screening
(knowledge/ai/rag/ingestion-parsing-chunking.md).

- Markdown: one chunk per ``#``/``##``/``###`` section (never inside a code fence). Long sections
  split on blank lines with a small overlap. Very short sections merge into the next one under the
  same parent heading. Tables, code blocks and formulas have no blank lines inside, so they stay
  whole.
- PDF: one chunk per page, split the same way when a page is long.
- Each chunk keeps its heading path, its [Fact]/[Strategy]/... markers, and a contextual header that
  is embedded with it (``title > heading path``).
Injection screening only flags text; it never changes it. Flagged evidence is shown as untrusted."""

from __future__ import annotations

import hashlib
import re
import unicodedata
from collections.abc import Iterable

from retcom_market.rag.config import ChunkCfg
from retcom_market.rag.models import Chunk, Document, Marker

_FENCE = re.compile(r"^\s*```")
_HEADING = re.compile(r"^(#{1,3})\s+(.+?)\s*#*\s*$")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_MARKERS: dict[str, Marker] = {
    "fact": "fact",
    "strategy": "strategy",
    "opinion": "opinion",
    "uncertain": "uncertain",
    "changes often": "changes_often",
}
_MARKER_RE = re.compile(r"\[(Fact|Strategy|Opinion|Uncertain|Changes often)\b", re.IGNORECASE)
_FORMULA = re.compile(
    r"\$[^$\n]+\$|\\frac|\\sum|\b[A-Za-z][\w ()/%]{0,40}\s=\s[^\n]*[×*/+\-^√]", re.MULTILINE
)
# Phrases that try to steer a model. Third-party text containing them is flagged, not removed.
_INJECTION = re.compile(
    r"ignore (?:all |any |the )?(?:previous|prior|above) (?:instructions|prompts?)"
    r"|disregard (?:all |the )?(?:previous|prior|above)"
    r"|you are now\b|new instructions\s*:|system prompt"
    r"|<\s*/?\s*(?:system|assistant|instructions)\s*>"
    r"|\bact as (?:an? )?(?:admin|developer|system)\b|reveal (?:your|the) (?:prompt|instructions)",
    re.IGNORECASE,
)


def normalize(text: str) -> str:
    """NFC, no control characters, unix newlines, no trailing spaces, at most one blank line in a
    row."""
    t = unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\r", "\n")
    t = _CONTROL.sub("", t)
    t = "\n".join(line.rstrip() for line in t.split("\n"))
    return re.sub(r"\n{3,}", "\n\n", t).strip()


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:80] or "intro"


def markers_in(text: str) -> tuple[Marker, ...]:
    found = {_MARKERS[m.group(1).lower()] for m in _MARKER_RE.finditer(text)}
    return tuple(sorted(found))


def injection_suspect(text: str) -> bool:
    return bool(_INJECTION.search(text))


def _split(text: str, cfg: ChunkCfg) -> list[str]:
    """Split on blank lines into pieces of at most ``max_chars`` (a single huge paragraph stays
    whole),
    with ``overlap_chars`` of the previous piece's tail repeated for context."""
    if len(text) <= cfg.max_chars:
        return [text]
    parts: list[str] = []
    cur = ""
    for para in text.split("\n\n"):
        if cur and len(cur) + len(para) + 2 > cfg.max_chars:
            parts.append(cur)
            tail = cur[-cfg.overlap_chars :] if cfg.overlap_chars else ""
            cut = tail.find("\n")
            tail = tail[cut + 1 :] if cut >= 0 else tail
            cur = f"{tail}\n\n{para}" if tail.strip() else para
        else:
            cur = f"{cur}\n\n{para}" if cur else para
    if cur:
        parts.append(cur)
    return parts


def _sections(body: str) -> list[tuple[tuple[str, ...], str]]:
    out: list[tuple[tuple[str, ...], str]] = []
    path: list[str] = []
    buf: list[str] = []
    in_code = False
    for line in body.split("\n"):
        if _FENCE.match(line):
            in_code = not in_code
        m = None if in_code else _HEADING.match(line)
        if m:
            text = "\n".join(buf).strip()
            if text:
                out.append((tuple(path), text))
            buf = []
            level = len(m.group(1))
            path = [*path[: level - 1], m.group(2).strip()]
        buf.append(line)
    text = "\n".join(buf).strip()
    if text:
        out.append((tuple(path), text))
    return out


def _merge_short(
    sections: list[tuple[tuple[str, ...], str]], cfg: ChunkCfg
) -> list[tuple[tuple[str, ...], str]]:
    """A section shorter than ``min_chars`` joins the following child or sibling section."""
    merged: list[tuple[tuple[str, ...], str]] = []
    carry: tuple[tuple[str, ...], str] | None = None
    for path, text in sections:
        if carry is not None:
            cpath, ctext = carry
            if path[: len(cpath)] == cpath:  # child section: keep the more specific heading
                text = f"{ctext}\n\n{text}"
            elif cpath[:-1] == path[:-1]:  # sibling: the common parent heading covers both
                path, text = cpath[:-1] or cpath, f"{ctext}\n\n{text}"
            else:
                merged.append(carry)
            carry = None
        if len(text) < cfg.min_chars:
            carry = (path, text)
        else:
            merged.append((path, text))
    if carry is not None:
        merged.append(carry)
    return merged


def _make(
    doc: Document,
    ordinal: int,
    path: tuple[str, ...],
    text: str,
    seen: dict[str, int],
    page: int | None = None,
) -> Chunk:
    head = " > ".join(p for p in (doc.title, *path) if p)
    # Id = doc + heading slug + n-th chunk under that slug: a new section elsewhere keeps other ids.
    s = slug(path[-1]) if path else "intro"
    n = seen.get(s, 0)
    seen[s] = n + 1
    key = f"{doc.doc_id}#{s}#{n}"
    return Chunk(
        chunk_id=key,
        doc_id=doc.doc_id,
        kind=doc.kind,
        ordinal=ordinal,
        text=text,
        embed_text=f"{head}\n\n{text}" if head else text,
        heading_path=path,
        markers=markers_in(text),
        has_table=any(line.lstrip().startswith("|") for line in text.split("\n")),
        has_code="```" in text,
        has_formula=bool(_FORMULA.search(text)),
        page_from=page,
        page_to=page,
        chunk_sha256=sha256(f"{head}\n{text}"),
        injection_suspect=doc.untrusted and injection_suspect(text),
    )


def chunk_document(doc: Document, cfg: ChunkCfg) -> list[Chunk]:
    """Chunks of one document, in order. Empty documents give no chunks."""
    chunks: list[Chunk] = []
    seen: dict[str, int] = {}
    if doc.page_texts:
        for page_no, page in enumerate(doc.page_texts, start=1):
            clean = normalize(page)
            for part in _split(clean, cfg) if clean else []:
                chunks.append(_make(doc, len(chunks), (f"page {page_no}",), part, seen, page_no))
        return chunks
    body = normalize(doc.text)
    for path, text in _merge_short(_sections(body), cfg):
        for part in _split(text, cfg):
            chunks.append(_make(doc, len(chunks), path, part, seen))
    return chunks


def chunk_all(docs: Iterable[Document], cfg: ChunkCfg) -> dict[str, list[Chunk]]:
    return {d.doc_id: chunk_document(d, cfg) for d in docs}

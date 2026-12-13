"""Document loaders for each source kind. Read-only: they never change the source.

- knowledge: ``stock-market/knowledge/**.md`` with metadata from the catalog (``kb/catalog.py``);
  README indexes and ``catalog.json`` are skipped (they only point to other files).
- news: stored items from the ``news`` schema (not duplicates), title + summary, with URL and time.
  Untrusted.
- company_doc: files the user puts in ``data/raw/inbox/filings/`` by hand (NSE/BSE terms allow no
  automated download), named ``<SYMBOL>__<YYYY-MM-DD>__<type>.pdf|.txt``. Untrusted.
- strategy_doc: one document per strategy template in the REGISTRY (rules, parameters, data needs),
  built from code. Agent prompts are internal and are NOT indexed."""

from __future__ import annotations

import hashlib
import inspect
import re
from collections.abc import Iterator
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from retcom_market.kb import frontmatter
from retcom_market.kb.catalog import build_catalog
from retcom_market.rag.models import Document

IST = ZoneInfo("Asia/Kolkata")
REPO = Path(__file__).resolve().parents[3]
KNOWLEDGE_ROOT = REPO / "knowledge"
FILINGS_INBOX = REPO / "data" / "raw" / "inbox" / "filings"
MAX_FILE_BYTES = 32 * 1024 * 1024
MAX_PDF_PAGES = 600
_FILING_NAME = re.compile(
    r"^(?P<sym>[A-Z0-9&\-]{1,20})__(?P<d>\d{4}-\d{2}-\d{2})__(?P<t>[a-z0-9\-]{2,40})$"
)
_REGION = {"IN": "IN", "US": "US"}


def _as_date(v: object) -> date | None:
    if isinstance(v, date):
        return v
    if isinstance(v, str):
        try:
            return date.fromisoformat(v)
        except ValueError:
            return None
    return None


def _strs(v: object) -> tuple[str, ...]:
    return tuple(str(x) for x in v) if isinstance(v, list) else ()


def knowledge_documents(root: Path = KNOWLEDGE_ROOT) -> Iterator[Document]:
    for rec in build_catalog(root):
        rel = str(rec["path"])  # repo-relative: knowledge/<folder>/<file>.md
        if rec.get("doc_type") == "index" or not rel.endswith(".md"):
            continue
        text = (root.parent / rel).read_text(encoding="utf-8")
        if frontmatter.has_front_matter(text):
            text = frontmatter.parse(text).body
        yield Document(
            doc_id=str(rec["id"]),
            kind="knowledge",
            source=rel,
            title=str(rec.get("title") or "")[:300],
            text=text,
            domain=str(rec.get("domain") or ""),
            subdomain=str(rec.get("subdomain") or ""),
            doc_type=str(rec.get("doc_type") or ""),
            markets=_strs(rec.get("markets")),
            asset_classes=_strs(rec.get("asset_classes")),
            review_by=_as_date(rec.get("review_by")),
            reliability=str(rec.get("reliability") or ""),
        )


def news_documents(s: Session, since: datetime) -> Iterator[Document]:
    from retcom_market.news.db import Item

    q = (
        select(Item)
        .where(Item.published_at >= since, Item.duplicate_of.is_(None))
        .order_by(Item.published_at.desc())
        .limit(5000)
    )
    for it in s.scalars(q):
        yield Document(
            doc_id=f"news:{it.id}",
            kind="news",
            source=it.url[:600],
            title=it.title[:300],
            text=f"{it.title}\n\n{it.summary}".strip(),
            domain="news",
            subdomain=",".join(it.categories)[:60],
            markets=(_REGION.get(it.region, "global"),),
            symbols=tuple(it.symbols),
            published_at=it.published_at
            if it.published_at.tzinfo
            else it.published_at.replace(tzinfo=UTC),
            untrusted=True,
        )


def _pdf_pages(path: Path) -> tuple[str, ...]:
    from pypdf import PdfReader

    reader = PdfReader(str(path), strict=False)
    pages = []
    for i, page in enumerate(reader.pages):
        if i >= MAX_PDF_PAGES:
            break
        pages.append(page.extract_text() or "")
    return tuple(pages)


def filing_documents(inbox: Path = FILINGS_INBOX) -> Iterator[Document]:
    """Files that do not follow the naming rule, or are too big, are skipped (reported by quality
    checks)."""
    if not inbox.is_dir():
        return
    for path in sorted(inbox.iterdir()):
        if path.suffix.lower() not in (".pdf", ".txt") or not path.is_file():
            continue
        m = _FILING_NAME.match(path.stem)
        if m is None or path.stat().st_size > MAX_FILE_BYTES:
            continue
        raw = path.read_bytes()
        d = date.fromisoformat(m.group("d"))
        pages = _pdf_pages(path) if path.suffix.lower() == ".pdf" else ()
        yield Document(
            doc_id=f"doc:{hashlib.sha256(raw).hexdigest()[:16]}",
            kind="company_doc",
            source=f"data/raw/inbox/filings/{path.name}",
            title=f"{m.group('sym')} {m.group('t').replace('-', ' ')} {d.isoformat()}",
            text="" if pages else raw.decode("utf-8", errors="replace"),
            page_texts=pages,
            domain="company",
            doc_type=m.group("t"),
            markets=("IN",),
            symbols=(m.group("sym"),),
            published_at=datetime.combine(d, time(0), IST).astimezone(UTC),
            untrusted=True,
        )


def strategy_documents() -> Iterator[Document]:
    from retcom_market.strategies.templates import REGISTRY

    for sid, s in sorted(REGISTRY.items()):
        doc = inspect.getdoc(type(s)) or ""
        params = "\n".join(f"| {p.name} | {p.default} | {p.lo} – {p.hi} |" for p in s.params)
        text = (
            f"# Strategy {sid}\n\n{doc}\n\n## Facts\n"
            f"- Owner agent: {s.agent}\n- Style: {s.style}\n- Timeframe: {s.timeframe}\n"
            f"- Decision time (IST): {s.decide_at.isoformat(timespec='minutes')}\n"
            f"- Data needs: {', '.join(sorted(s.needs)) or 'price only'}\n\n"
            f"## Parameters\n| Name | Default | Range |\n|---|---|---|\n{params}\n"
        )
        yield Document(
            doc_id=f"strategy:{sid}",
            kind="strategy_doc",
            source=f"stock-market/src/retcom_market/strategies ({sid})",
            title=f"Strategy {sid}",
            text=text,
            domain="strategy",
            subdomain=str(s.agent),
            markets=("IN",),
        )


def news_since(now: datetime, days: int) -> datetime:
    return now - timedelta(days=days)

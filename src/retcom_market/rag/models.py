"""Documents, chunks and search results of the knowledge search.

Every result keeps its source (path or URL), heading, dates and a stale flag, so it can be cited in
the UI. ``untrusted`` marks third-party text (news, company documents): the advisor treats it as
data, never as instructions."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

SourceKind = Literal["knowledge", "news", "company_doc", "strategy_doc"]
SOURCE_KINDS: tuple[SourceKind, ...] = ("knowledge", "news", "company_doc", "strategy_doc")
Marker = Literal["fact", "strategy", "opinion", "uncertain", "changes_often"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Document(_Strict):
    doc_id: str = Field(min_length=1, max_length=300)
    kind: SourceKind
    source: str = Field(min_length=1, max_length=600)  # repo-relative path or URL
    title: str = Field(default="", max_length=300)
    text: str
    page_texts: tuple[str, ...] = ()  # PDFs: one entry per page (then ``text`` is ignored)
    domain: str = ""
    subdomain: str = ""
    doc_type: str = ""
    markets: tuple[str, ...] = ()
    asset_classes: tuple[str, ...] = ()
    symbols: tuple[str, ...] = ()
    published_at: AwareDatetime | None = None
    review_by: date | None = None
    reliability: str = ""
    untrusted: bool = False


class Chunk(_Strict):
    chunk_id: str
    doc_id: str
    kind: SourceKind
    ordinal: int = Field(ge=0)
    text: str  # what the reader sees
    embed_text: str  # text + contextual header (title > heading path), what gets embedded
    heading_path: tuple[str, ...] = ()
    markers: tuple[Marker, ...] = ()
    has_table: bool = False
    has_code: bool = False
    has_formula: bool = False
    page_from: int | None = None
    page_to: int | None = None
    chunk_sha256: str
    injection_suspect: bool = False


class SearchFilters(_Strict):
    """Allow-listed filters only (no free-form payload conditions)."""

    symbols: tuple[str, ...] = Field(default=(), max_length=10)
    domain: str | None = Field(default=None, max_length=60)
    subdomain: str | None = Field(default=None, max_length=60)
    markets: tuple[Literal["IN", "US", "global"], ...] = ()
    asset_classes: tuple[str, ...] = Field(default=(), max_length=6)
    published_after: AwareDatetime | None = None
    published_before: AwareDatetime | None = None


class SearchQuery(_Strict):
    text: str = Field(min_length=2, max_length=500)
    kinds: tuple[SourceKind, ...] = Field(default=("knowledge",), min_length=1, max_length=4)
    filters: SearchFilters = SearchFilters()
    top_k: int | None = Field(default=None, ge=1, le=50)


class Evidence(_Strict):
    citation: str  # stable id, e.g. kb:05-technical-analysis/indicators.md#rsi
    kind: SourceKind
    title: str
    source: str
    heading: str
    snippet: str
    score: float
    markers: tuple[Marker, ...] = ()
    symbols: tuple[str, ...] = ()
    published_at: datetime | None = None
    review_by: date | None = None
    stale: bool = False
    untrusted: bool = False
    injection_suspect: bool = False


class SearchResult(_Strict):
    query: str
    mode: str
    results: tuple[Evidence, ...]
    missing: tuple[str, ...] = ()  # e.g. a kind whose collection does not exist yet
    as_of: AwareDatetime

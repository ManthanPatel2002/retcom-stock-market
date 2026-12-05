"""Common connector interface and the strict schema for one untrusted feed entry."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated, Protocol

from pydantic import BaseModel, ConfigDict, Field

MAX_ENTRIES_PER_FEED = 300


class RawEntry(BaseModel):
    """One entry as published by the source, validated but not yet cleaned."""

    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)

    external_id: Annotated[str, Field(min_length=1, max_length=500)]
    title: Annotated[str, Field(min_length=1, max_length=2000)]
    link: Annotated[str, Field(pattern=r"^https?://[^\s]{3,1990}$")]
    summary_html: Annotated[str, Field(max_length=100_000)] = ""
    published_raw: Annotated[str, Field(max_length=100)] | None = None
    raw_categories: tuple[Annotated[str, Field(max_length=200)], ...] = ()


@dataclass(frozen=True, slots=True)
class ParseResult:
    entries: tuple[RawEntry, ...]
    invalid: int


class ParseError(Exception):
    """The whole document could not be parsed (malformed, forbidden constructs, wrong type)."""


class Connector(Protocol):
    def parse(self, body: bytes) -> ParseResult: ...

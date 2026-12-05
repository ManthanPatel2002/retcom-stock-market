"""Duplicate detection across sources: exact URL is handled by the DB; here, title similarity."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from rapidfuzz import fuzz

SIMILARITY_THRESHOLD = 90.0
WINDOW = timedelta(hours=48)
MIN_TOKENS = 4
MIN_LENGTH_RATIO = 0.6
_NON_WORD = re.compile(r"[^\w\s]")


@dataclass(frozen=True, slots=True)
class RecentItem:
    id: int
    title: str
    tier: int
    published_at: datetime


@dataclass(frozen=True, slots=True)
class DedupDecision:
    """``duplicate_of``: the new item is a copy of that primary.
    ``demote``: the new item is better (lower tier) and the old primary becomes its duplicate."""

    duplicate_of: int | None = None
    demote: int | None = None
    score: float = 0.0


def _tokens(title: str) -> list[str]:
    return _NON_WORD.sub(" ", title.lower()).split()


def similarity(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    if len(ta) < MIN_TOKENS or len(tb) < MIN_TOKENS:
        return 100.0 if ta == tb and ta else 0.0
    if min(len(ta), len(tb)) / max(len(ta), len(tb)) < MIN_LENGTH_RATIO:
        return 0.0
    return float(fuzz.token_set_ratio(" ".join(ta), " ".join(tb)))


def decide(
    title: str, tier: int, published_at: datetime, recent: Sequence[RecentItem]
) -> DedupDecision:
    best: RecentItem | None = None
    best_score = 0.0
    for other in recent:
        if abs(other.published_at - published_at) > WINDOW:
            continue
        score = similarity(title, other.title)
        if score >= SIMILARITY_THRESHOLD and score > best_score:
            best, best_score = other, score
    if best is None:
        return DedupDecision()
    if tier < best.tier:
        return DedupDecision(demote=best.id, score=best_score)
    return DedupDecision(duplicate_of=best.id, score=best_score)

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

import pytest

from retcom_market.news.config import SourceConfig
from retcom_market.news.dedup import RecentItem
from retcom_market.news.models import HighEvent, Region, TaggedItem
from retcom_market.news.store import FetchRunRecord, SourceState, ingest_batch
from retcom_market.news.tagging import SymbolIndex

FIXTURES = Path(__file__).parent / "fixtures"
NOW = datetime(2026, 12, 5, 6, 0, tzinfo=UTC)


def fixture_bytes(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


def make_source(**overrides: object) -> SourceConfig:
    data: dict[str, object] = {
        "key": "sample",
        "name": "Sample feed",
        "kind": "rss",
        "url": "https://news.example.com/rss.xml",
        "region": Region.IN,
        "tier": 3,
        "interval_s": 120,
        "naive_tz": "Asia/Kolkata",
    }
    data.update(overrides)
    return SourceConfig.model_validate(data)


@pytest.fixture(scope="session")
def symbols() -> SymbolIndex:
    return SymbolIndex.load()


class MemoryStore:
    """In-memory NewsStore for unit tests (same dedup loop as the SQL store)."""

    def __init__(self) -> None:
        self.items: dict[int, TaggedItem] = {}
        self.dup_of: dict[int, int | None] = {}
        self.urls: set[str] = set()
        self.runs: list[FetchRunRecord] = []
        self.states: dict[str, SourceState] = {}
        self.events: list[HighEvent] = []
        self._next = 1

    # BatchOps
    def recent_primary(self, since: datetime) -> list[RecentItem]:
        return [
            RecentItem(i, t.item.title, t.item.tier, t.item.published_at)
            for i, t in self.items.items()
            if self.dup_of[i] is None and t.item.published_at >= since
        ]

    def add_item(self, tagged: TaggedItem, duplicate_of: int | None) -> int | None:
        if tagged.item.url_hash in self.urls:
            return None
        self.urls.add(tagged.item.url_hash)
        item_id = self._next
        self._next += 1
        self.items[item_id] = tagged
        self.dup_of[item_id] = duplicate_of
        return item_id

    def mark_duplicate(self, item_id: int, of_id: int) -> None:
        self.dup_of[item_id] = of_id

    # NewsStore
    def source_state(self, key: str) -> SourceState:
        return self.states.get(key, SourceState(None, None))

    def high_events(self, start: datetime, end: datetime) -> list[HighEvent]:
        return [e for e in self.events if start <= e.scheduled_at <= end]

    def ingest(self, source_key: str, items: Sequence[TaggedItem]) -> tuple[int, int]:
        return ingest_batch(self, items)

    def record_fetch(self, run: FetchRunRecord, state: SourceState | None) -> None:
        self.runs.append(run)
        if state is not None:
            self.states[run.source_key] = state


@pytest.fixture
def memory_store() -> MemoryStore:
    return MemoryStore()

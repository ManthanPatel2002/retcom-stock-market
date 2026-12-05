"""One poll of one source: fetch → parse → normalise → tag → dedup + store → log."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from retcom_market.news.config import SourceConfig
from retcom_market.news.connectors import connector_for
from retcom_market.news.connectors.base import ParseError
from retcom_market.news.http import Fetcher, FetchError
from retcom_market.news.models import FetchStats, TaggedItem
from retcom_market.news.normalize import NormalizeError, normalize
from retcom_market.news.store import FetchRunRecord, NewsStore, SourceState
from retcom_market.news.tagging import SymbolIndex, tag

log = logging.getLogger("retcom.news.pipeline")
EVENT_LOOKAROUND = timedelta(days=3)
MAX_ITEM_AGE = timedelta(days=30)  # feeds such as BEA keep years-old releases


class SourceFailed(Exception):
    def __init__(self, kind: str) -> None:
        super().__init__(kind)
        self.kind = kind


def utcnow() -> datetime:
    return datetime.now(UTC)


class SourcePoller:
    def __init__(
        self,
        fetcher: Fetcher,
        store: NewsStore,
        symbols: SymbolIndex,
        *,
        now: Callable[[], datetime] = utcnow,
    ) -> None:
        self._fetcher = fetcher
        self._store = store
        self._symbols = symbols
        self._now = now

    async def poll(self, source: SourceConfig) -> FetchStats:
        started = self._now()
        t0 = time.perf_counter()
        state = await asyncio.to_thread(self._store.source_state, source.key)
        try:
            result = await self._fetcher.get(
                source.url, etag=state.etag, last_modified=state.last_modified
            )
            if result.not_modified:
                stats = FetchStats(not_modified=True)
                new_state = state
            else:
                stats = await asyncio.to_thread(self._process, source, result.body, started)
                new_state = SourceState(result.etag, result.last_modified)
        except (FetchError, ParseError) as exc:
            kind = exc.kind if isinstance(exc, FetchError) else f"parse:{exc}"
            await self._record(source, started, t0, "error", FetchStats(), kind, None)
            raise SourceFailed(kind) from exc
        status = "not_modified" if stats.not_modified else "ok"
        await self._record(source, started, t0, status, stats, None, new_state)
        return stats

    def _process(self, source: SourceConfig, body: bytes, fetched_at: datetime) -> FetchStats:
        parsed = connector_for(source.kind).parse(body)
        events = self._store.high_events(
            fetched_at - EVENT_LOOKAROUND, fetched_at + EVENT_LOOKAROUND
        )
        tagged: list[TaggedItem] = []
        invalid = parsed.invalid
        stale = 0
        for entry in parsed.entries:
            try:
                item = normalize(entry, source, fetched_at)
            except (NormalizeError, ValueError):
                invalid += 1
                continue
            if item.published_at < fetched_at - MAX_ITEM_AGE:
                stale += 1
                continue
            tags = tag(
                item,
                symbols=self._symbols,
                high_events=events,
                default_categories=source.default_categories,
            )
            tagged.append(TaggedItem(item, tags))
        new, dups = self._store.ingest(source.key, tagged)
        return FetchStats(
            fetched=len(parsed.entries), new=new, duplicates=dups, invalid=invalid, stale=stale
        )

    async def _record(
        self,
        source: SourceConfig,
        started: datetime,
        t0: float,
        status: str,
        stats: FetchStats,
        error: str | None,
        state: SourceState | None,
    ) -> None:
        duration_ms = int((time.perf_counter() - t0) * 1000)
        run = FetchRunRecord(source.key, started, duration_ms, status, stats, error)
        fields = {
            "source": source.key,
            "status": status,
            "latency_ms": duration_ms,
            "fetched": stats.fetched,
            "new": stats.new,
            "duplicates": stats.duplicates,
            "invalid": stats.invalid,
            "stale": stats.stale,
        }
        if error:
            log.warning("fetch_failed", extra=fields | {"error": error})
        else:
            log.info("fetch_done", extra=fields)
        try:
            await asyncio.to_thread(self._store.record_fetch, run, state)
        except Exception:  # bookkeeping must not hide the fetch result
            log.exception("record_fetch_failed", extra={"source": source.key})

"""Wiring: builds the jobs (news sources, calendar, actuals, retention) for the scheduler."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from retcom_market.news.calendar_sync import ACTUAL_SERIES, fetch_bls_actuals, parse_bls_ics
from retcom_market.news.config import NewsConfig, SourceConfig
from retcom_market.news.http import Fetcher
from retcom_market.news.models import CalendarEventIn
from retcom_market.news.pipeline import SourcePoller
from retcom_market.news.scheduler import Job
from retcom_market.news.store import SqlNewsStore

log = logging.getLogger("retcom.news.service")


@dataclass
class NewsService:
    cfg: NewsConfig
    fetcher: Fetcher
    store: SqlNewsStore
    poller: SourcePoller
    manual_events: tuple[CalendarEventIn, ...]
    bls_api_key: str | None = None
    now: Callable[[], datetime] = lambda: datetime.now(UTC)

    async def poll_source(self, source: SourceConfig) -> None:
        await self.poller.poll(source)

    async def sync_calendar(self) -> int:
        """Manual TOML events + BLS ICS. A failing ICS fetch still keeps the manual events."""
        count = await asyncio.to_thread(self.store.upsert_events, self.manual_events)
        result = await self.fetcher.get(self.cfg.calendar.bls_ics_url)
        events = await asyncio.to_thread(parse_bls_ics, result.body, self.now())
        count += await asyncio.to_thread(self.store.upsert_events, events)
        log.info("calendar_synced", extra={"events": count, "bls_ics": len(events)})
        return count

    async def update_actuals(self) -> int:
        """Poll BLS only while a mapped US release is due and still missing its actual."""
        now = self.now()
        lookback = timedelta(hours=self.cfg.calendar.actuals_lookback_hours)
        pending = await asyncio.to_thread(
            self.store.pending_events, list(ACTUAL_SERIES), now - lookback, now
        )
        if not pending:
            return 0
        updates = await fetch_bls_actuals(
            self.fetcher, self.cfg.calendar.bls_api_url, pending, self.bls_api_key
        )
        for u in updates:
            await asyncio.to_thread(
                self.store.set_values,
                u.event_id,
                actual=u.actual,
                previous=u.previous,
                released=True,
            )
        log.info("actuals_updated", extra={"pending": len(pending), "updated": len(updates)})
        return len(updates)

    async def prune(self) -> tuple[int, int]:
        r = self.cfg.retention
        raw, runs = await asyncio.to_thread(
            self.store.prune, self.now(), r.raw_days, r.fetch_runs_days
        )
        log.info("retention_pruned", extra={"raw_items": raw, "fetch_runs": runs})
        return raw, runs

    def jobs(self) -> list[Job]:
        jobs = [
            Job(f"source:{s.key}", s.interval_s, _bind(self.poll_source, s))
            for s in self.cfg.enabled_sources
        ]
        jobs.append(
            Job("calendar", self.cfg.calendar.bls_ics_interval_s, self.sync_calendar, False)
        )
        jobs.append(
            Job("actuals", self.cfg.calendar.bls_actuals_interval_s, self.update_actuals, False)
        )
        jobs.append(Job("retention", 86_400, self.prune, False))
        return jobs

    async def run_all_once(self) -> dict[str, str]:
        """One pass over every enabled source + calendar (used by ``once`` and tests)."""
        results: dict[str, str] = {}

        async def guarded(name: str, coro: Callable[[], Awaitable[object]]) -> None:
            try:
                await coro()
                results[name] = "ok"
            except Exception as exc:  # isolation: one broken source never stops the others
                results[name] = getattr(exc, "kind", type(exc).__name__)

        await asyncio.gather(
            *(guarded(s.key, _bind(self.poll_source, s)) for s in self.cfg.enabled_sources),
            guarded("calendar", self.sync_calendar),
        )
        await guarded("actuals", self.update_actuals)
        return results


def _bind(
    fn: Callable[[SourceConfig], Awaitable[None]], source: SourceConfig
) -> Callable[[], Awaitable[None]]:
    async def call() -> None:
        await fn(source)

    return call

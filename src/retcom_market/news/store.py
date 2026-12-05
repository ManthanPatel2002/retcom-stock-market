"""Persistence. All SQL goes through the ORM / SQLAlchemy Core with bound parameters.

``ingest_batch`` holds the dedup loop so the in-memory test store and the Postgres store share it.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Protocol

from sqlalchemy import case, delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from retcom_market.news import db
from retcom_market.news.config import SourceConfig
from retcom_market.news.dedup import WINDOW, RecentItem, decide
from retcom_market.news.models import (
    CalendarEventIn,
    Category,
    EventStatus,
    FetchStats,
    HighEvent,
    Impact,
    TaggedItem,
)


@dataclass(frozen=True, slots=True)
class SourceState:
    etag: str | None
    last_modified: str | None


@dataclass(frozen=True, slots=True)
class FetchRunRecord:
    source_key: str
    started_at: datetime
    duration_ms: int
    status: str  # ok | not_modified | error
    stats: FetchStats
    error_type: str | None = None


class BatchOps(Protocol):
    def recent_primary(self, since: datetime) -> list[RecentItem]: ...
    def add_item(self, tagged: TaggedItem, duplicate_of: int | None) -> int | None: ...
    def mark_duplicate(self, item_id: int, of_id: int) -> None: ...


class NewsStore(Protocol):
    def source_state(self, key: str) -> SourceState: ...
    def high_events(self, start: datetime, end: datetime) -> list[HighEvent]: ...
    def ingest(self, source_key: str, items: Sequence[TaggedItem]) -> tuple[int, int]: ...
    def record_fetch(self, run: FetchRunRecord, state: SourceState | None) -> None: ...


def ingest_batch(ops: BatchOps, items: Sequence[TaggedItem]) -> tuple[int, int]:
    """Insert items, linking near-duplicate titles. Returns (new, duplicates)."""
    if not items:
        return 0, 0
    oldest = min(t.item.published_at for t in items) - WINDOW
    recent = ops.recent_primary(oldest)
    new = dups = 0
    for tagged in sorted(items, key=lambda t: t.item.published_at):
        it = tagged.item
        decision = decide(it.title, it.tier, it.published_at, recent)
        item_id = ops.add_item(tagged, decision.duplicate_of)
        if item_id is None:
            continue  # same URL or same (source, external id) already stored
        new += 1
        if decision.duplicate_of is not None:
            dups += 1
            continue
        if decision.demote is not None:
            ops.mark_duplicate(decision.demote, item_id)
            recent = [r for r in recent if r.id != decision.demote]
            dups += 1
        recent.append(RecentItem(item_id, it.title, it.tier, it.published_at))
    return new, dups


class _SqlBatchOps:
    def __init__(self, session: Session, source_id: int) -> None:
        self._s = session
        self._source_id = source_id

    def recent_primary(self, since: datetime) -> list[RecentItem]:
        rows = self._s.execute(
            select(db.Item.id, db.Item.title, db.Item.tier, db.Item.published_at)
            .where(db.Item.published_at >= since, db.Item.duplicate_of.is_(None))
            .order_by(db.Item.published_at.desc())
            .limit(5000)
        ).all()
        return [RecentItem(r.id, r.title, r.tier, r.published_at) for r in rows]

    def add_item(self, tagged: TaggedItem, duplicate_of: int | None) -> int | None:
        it, tg = tagged.item, tagged.tags
        stmt = (
            insert(db.Item)
            .values(
                source_id=self._source_id,
                external_id=it.external_id,
                url=it.url,
                url_hash=it.url_hash,
                title=it.title,
                summary=it.summary,
                published_at=it.published_at,
                published_estimated=it.published_estimated,
                fetched_at=it.fetched_at,
                region=it.region.value,
                tier=it.tier,
                raw_categories=list(it.raw_categories),
                categories=[c.value for c in tg.categories],
                impact=tg.impact.value,
                impact_reason=tg.impact_reason,
                sectors=list(tg.sectors),
                symbols=list(tg.symbols),
                duplicate_of=duplicate_of,
            )
            .on_conflict_do_nothing()
            .returning(db.Item.id)
        )
        item_id = self._s.execute(stmt).scalar_one_or_none()
        if item_id is not None:
            self._s.add(
                db.RawItem(
                    source_id=self._source_id,
                    external_id=it.external_id,
                    fetched_at=it.fetched_at,
                    payload=_raw_payload(tagged),
                )
            )
        return item_id

    def mark_duplicate(self, item_id: int, of_id: int) -> None:
        self._s.execute(update(db.Item).where(db.Item.id == item_id).values(duplicate_of=of_id))
        self._s.execute(
            update(db.Item).where(db.Item.duplicate_of == item_id).values(duplicate_of=of_id)
        )


def _raw_payload(tagged: TaggedItem) -> dict[str, Any]:
    it = tagged.item
    return {
        "title": it.title,
        "summary": it.summary,
        "url": it.url,
        "published_at": it.published_at.isoformat(),
        "published_estimated": it.published_estimated,
        "raw_categories": list(it.raw_categories),
    }


class SqlNewsStore:
    def __init__(self, session_factory: Any) -> None:
        self._sf = session_factory

    def sync_sources(self, sources: Sequence[SourceConfig]) -> None:
        with self._sf.begin() as s:
            for src in sources:
                values = {
                    "key": src.key,
                    "name": src.name,
                    "kind": src.kind,
                    "url": src.url,
                    "region": src.region.value,
                    "tier": src.tier,
                    "interval_s": src.interval_s,
                    "enabled": src.enabled,
                }
                stmt = insert(db.Source).values(**values)
                stmt = stmt.on_conflict_do_update(
                    index_elements=[db.Source.key],
                    set_={k: stmt.excluded[k] for k in values if k != "key"},
                )
                s.execute(stmt)

    def _source_id(self, s: Session, key: str) -> int:
        source_id = s.execute(select(db.Source.id).where(db.Source.key == key)).scalar_one_or_none()
        if source_id is None:
            raise KeyError(f"unknown source {key}")
        return source_id

    def source_state(self, key: str) -> SourceState:
        with self._sf() as s:
            row = s.execute(
                select(db.Source.etag, db.Source.last_modified).where(db.Source.key == key)
            ).one_or_none()
        return SourceState(None, None) if row is None else SourceState(row.etag, row.last_modified)

    def high_events(self, start: datetime, end: datetime) -> list[HighEvent]:
        with self._sf() as s:
            rows = s.execute(
                select(
                    db.CalendarEvent.event_key,
                    db.CalendarEvent.category,
                    db.CalendarEvent.scheduled_at,
                ).where(
                    db.CalendarEvent.impact == Impact.HIGH.value,
                    db.CalendarEvent.scheduled_at.between(start, end),
                )
            ).all()
        return [HighEvent(r.event_key, Category(r.category), r.scheduled_at) for r in rows]

    def ingest(self, source_key: str, items: Sequence[TaggedItem]) -> tuple[int, int]:
        with self._sf.begin() as s:
            ops = _SqlBatchOps(s, self._source_id(s, source_key))
            return ingest_batch(ops, items)

    def record_fetch(self, run: FetchRunRecord, state: SourceState | None) -> None:
        ok = run.status != "error"
        with self._sf.begin() as s:
            s.add(
                db.FetchRun(
                    source_key=run.source_key,
                    started_at=run.started_at,
                    duration_ms=run.duration_ms,
                    status=run.status,
                    fetched=run.stats.fetched,
                    new=run.stats.new,
                    duplicates=run.stats.duplicates,
                    invalid=run.stats.invalid,
                    error_type=run.error_type,
                )
            )
            values: dict[str, Any]
            if ok:
                values = {"last_success_at": run.started_at, "consecutive_failures": 0}
                if state is not None:
                    values |= {"etag": state.etag, "last_modified": state.last_modified}
            else:
                values = {
                    "last_error_at": run.started_at,
                    "last_error": run.error_type,
                    "consecutive_failures": db.Source.consecutive_failures + 1,
                }
            s.execute(update(db.Source).where(db.Source.key == run.source_key).values(**values))

    # ----- calendar -----
    def upsert_events(self, events: Sequence[CalendarEventIn]) -> int:
        """Insert or refresh events. Stored actual/consensus/previous values are never erased."""
        if not events:
            return 0
        with self._sf.begin() as s:
            for ev in events:
                values: dict[str, Any] = {
                    "event_key": ev.event_key,
                    "title": ev.title,
                    "country": ev.country,
                    "category": ev.category.value,
                    "impact": ev.impact.value,
                    "scheduled_at": ev.scheduled_at,
                    "period": ev.period,
                    "unit": ev.unit,
                    "consensus": ev.consensus,
                    "actual": ev.actual,
                    "previous": ev.previous,
                    "status": ev.status.value,
                    "source": ev.source,
                    "source_url": ev.source_url,
                    "note": ev.note,
                }
                stmt = insert(db.CalendarEvent).values(**values)
                ex = stmt.excluded
                tbl = db.CalendarEvent
                stmt = stmt.on_conflict_do_update(
                    index_elements=[tbl.event_key, tbl.scheduled_at],
                    set_={
                        "title": ex.title,
                        "country": ex.country,
                        "category": ex.category,
                        "impact": ex.impact,
                        "period": ex.period,
                        "unit": ex.unit,
                        "source": ex.source,
                        "source_url": ex.source_url,
                        "note": ex.note,
                        "consensus": _coalesce(ex.consensus, tbl.consensus),
                        "actual": _coalesce(tbl.actual, ex.actual),
                        "previous": _coalesce(tbl.previous, ex.previous),
                        # never move a released event back to scheduled
                        "status": _keep_released(tbl.status, ex.status),
                        "updated_at": _now(),
                    },
                )
                s.execute(stmt)
        return len(events)

    def pending_events(
        self, keys: Sequence[str], start: datetime, end: datetime
    ) -> list[tuple[int, str, datetime, str | None]]:
        with self._sf() as s:
            rows = s.execute(
                select(
                    db.CalendarEvent.id,
                    db.CalendarEvent.event_key,
                    db.CalendarEvent.scheduled_at,
                    db.CalendarEvent.period,
                ).where(
                    db.CalendarEvent.event_key.in_(list(keys)),
                    db.CalendarEvent.status != EventStatus.RELEASED.value,
                    db.CalendarEvent.scheduled_at.between(start, end),
                )
            ).all()
        return [(r.id, r.event_key, r.scheduled_at, r.period) for r in rows]

    def set_values(
        self,
        event_id: int,
        *,
        actual: Any = None,
        previous: Any = None,
        consensus: Any = None,
        released: bool = False,
    ) -> None:
        values: dict[str, Any] = {"updated_at": _now()}
        if actual is not None:
            values["actual"] = actual
        if previous is not None:
            values["previous"] = previous
        if consensus is not None:
            values["consensus"] = consensus
        if released:
            values["status"] = EventStatus.RELEASED.value
        with self._sf.begin() as s:
            s.execute(
                update(db.CalendarEvent).where(db.CalendarEvent.id == event_id).values(**values)
            )

    def prune(self, now: datetime, raw_days: int, runs_days: int) -> tuple[int, int]:
        with self._sf.begin() as s:
            raw = s.execute(
                delete(db.RawItem).where(db.RawItem.fetched_at < now - timedelta(days=raw_days))
            ).rowcount
            runs = s.execute(
                delete(db.FetchRun).where(db.FetchRun.started_at < now - timedelta(days=runs_days))
            ).rowcount
        return int(raw or 0), int(runs or 0)


def _coalesce(a: Any, b: Any) -> Any:
    return func.coalesce(a, b)


def _keep_released(current: Any, incoming: Any) -> Any:
    return case((current == EventStatus.RELEASED.value, current), else_=incoming)


def _now() -> Any:
    return func.now()

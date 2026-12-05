"""PostgreSQL integration tests. Need TEST_DATABASE_URL (a disposable DB); skipped otherwise."""

from __future__ import annotations

import os
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from conftest import NOW, make_source
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.orm import Session, sessionmaker

from retcom_market.news import db, query
from retcom_market.news.config import load_manual_calendar
from retcom_market.news.models import (
    CalendarEventIn,
    Category,
    EventStatus,
    FetchStats,
    Impact,
    NewsItem,
    Region,
    TaggedItem,
    Tags,
)
from retcom_market.news.normalize import url_hash
from retcom_market.news.store import FetchRunRecord, SourceState, SqlNewsStore

URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = [pytest.mark.db, pytest.mark.skipif(not URL, reason="TEST_DATABASE_URL not set")]
ROOT = Path(__file__).resolve().parents[2]


def _alembic(action: str) -> None:
    from alembic import command
    from alembic.config import Config

    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    cfg.set_main_option("sqlalchemy.url", (URL or "").replace("%", "%%"))
    if action == "up":
        command.upgrade(cfg, "head")
    else:
        command.downgrade(cfg, "base")


@pytest.fixture(scope="module")
def engine() -> Iterator[object]:
    _alembic("down")
    _alembic("up")
    eng = create_engine(URL or "")
    yield eng
    eng.dispose()


@pytest.fixture
def sf(engine) -> Iterator[sessionmaker[Session]]:
    factory = sessionmaker(engine, expire_on_commit=False)
    yield factory
    with engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE news.items, news.raw_items, news.fetch_runs, news.calendar_events, "
                "news.sources RESTART IDENTITY CASCADE"
            )
        )


@pytest.fixture
def store(sf) -> SqlNewsStore:
    s = SqlNewsStore(sf)
    s.sync_sources([make_source(key="media", tier=3), make_source(key="rbi", tier=1)])
    return s


def tagged(
    title: str,
    url: str,
    *,
    source: str = "media",
    tier: int = 3,
    minutes: int = 0,
    impact: Impact = Impact.LOW,
    symbols: tuple[str, ...] = (),
    sectors: tuple[str, ...] = (),
    categories: tuple[Category, ...] = (Category.MARKETS_GENERAL,),
    region: Region = Region.IN,
) -> TaggedItem:
    item = NewsItem(
        source_key=source,
        external_id=url,
        url=url,
        url_hash=url_hash(url),
        title=title,
        summary="s",
        published_at=NOW + timedelta(minutes=minutes),
        published_estimated=False,
        fetched_at=NOW,
        region=region,
        tier=tier,
    )
    return TaggedItem(item, Tags(categories, impact, "test", sectors, symbols))


def test_migration_creates_schema_and_indexes(engine):
    insp = inspect(engine)
    assert set(insp.get_table_names(schema="news")) >= {
        "sources",
        "items",
        "raw_items",
        "fetch_runs",
        "calendar_events",
        "alembic_version",
    }
    idx = {i["name"] for i in insp.get_indexes("items", schema="news")}
    assert {
        "ix_items_published_at",
        "ix_items_impact_published_at",
        "ix_items_symbols",
        "ix_items_sectors",
    } <= idx
    assert "items" not in insp.get_table_names(schema="public")


def test_models_match_migration(engine):
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext

    with engine.connect() as conn:
        ctx = MigrationContext.configure(
            conn,
            opts={
                "include_schemas": True,
                "version_table_schema": "news",
                "include_name": lambda n, t, p: t != "schema" or n == "news",
            },
        )
        assert compare_metadata(ctx, db.metadata) == []


def test_sync_sources_upserts(store, sf):
    store.sync_sources([make_source(key="media", tier=3, interval_s=300, enabled=False)])
    with sf() as s:
        row = s.scalars(select(db.Source).where(db.Source.key == "media")).one()
    assert (row.interval_s, row.enabled) == (300, False)


def test_ingest_dedups_by_url_and_title_and_keeps_raw(store, sf):
    new, dups = store.ingest(
        "media",
        [
            tagged("Infosys bags $500 million deal from European bank", "https://a.example.com/1"),
            tagged(
                "Infosys bags $500 mn deal from a European bank",
                "https://b.example.com/2",
                minutes=3,
            ),
        ],
    )
    assert (new, dups) == (2, 1)
    assert store.ingest("media", [tagged("Other", "https://a.example.com/1")]) == (0, 0)
    with sf() as s:
        assert s.scalar(select(text("count(*)")).select_from(db.RawItem)) == 2
        dup = s.scalars(select(db.Item).where(db.Item.url == "https://b.example.com/2")).one()
        assert dup.duplicate_of == 1


def test_official_copy_becomes_primary(store, sf):
    store.ingest(
        "media",
        [tagged("Federal Reserve issues FOMC statement after meeting", "https://m.example.com/1")],
    )
    store.ingest(
        "rbi",
        [
            tagged(
                "Federal Reserve issues FOMC statement after meeting",
                "https://o.example.com/1",
                source="rbi",
                tier=1,
                minutes=1,
            )
        ],
    )
    with sf() as s:
        media = s.scalars(select(db.Item).where(db.Item.url == "https://m.example.com/1")).one()
        assert media.duplicate_of == 2


def test_latest_news_filters(store, sf):
    store.ingest(
        "media",
        [
            tagged(
                "RBI hikes repo rate by fifty basis points",
                "https://a.example.com/1",
                impact=Impact.HIGH,
                sectors=("banks",),
                categories=(Category.MONETARY_POLICY,),
            ),
            tagged(
                "Infosys wins large deal from US retailer client",
                "https://a.example.com/2",
                minutes=5,
                impact=Impact.MEDIUM,
                symbols=("NSE:INFY",),
                sectors=("it",),
            ),
            tagged(
                "US stocks close mixed on Friday session trade",
                "https://a.example.com/3",
                minutes=10,
                region=Region.US,
            ),
        ],
    )
    with sf() as s:
        all_ = query.latest_news(s)
        assert [r.url[-1] for r in all_] == ["3", "2", "1"]  # newest first
        assert [r.url[-1] for r in query.latest_news(s, symbol="infy")] == ["2"]
        assert [r.url[-1] for r in query.latest_news(s, sector="banks")] == ["1"]
        assert [r.url[-1] for r in query.latest_news(s, impact=Impact.HIGH)] == ["1"]
        assert [r.url[-1] for r in query.latest_news(s, min_impact=Impact.MEDIUM)] == ["2", "1"]
        assert [r.url[-1] for r in query.latest_news(s, region=Region.US)] == ["3"]
        assert [r.url[-1] for r in query.latest_news(s, category=Category.MONETARY_POLICY)] == ["1"]
        assert [r.url[-1] for r in query.latest_news(s, since=NOW + timedelta(minutes=4))] == [
            "3",
            "2",
        ]
        assert len(query.latest_news(s, limit=1)) == 1
        rec = all_[0]
        assert rec.source == "media" and rec.published_at.tzinfo is not None
        assert rec.to_dict()["published_at"].endswith("+00:00")
        with pytest.raises(ValueError):
            query.latest_news(s, limit=0)
        with pytest.raises(ValueError):
            query.latest_news(s, sector="x' OR 1=1 --")
        with pytest.raises(ValueError):
            query.latest_news(s, symbol="INFY' OR '1'='1")


def ev(key: str, when: datetime, **kw: object) -> CalendarEventIn:
    data: dict[str, object] = {
        "event_key": key,
        "title": key,
        "country": "US",
        "category": Category.INFLATION,
        "impact": Impact.HIGH,
        "scheduled_at": when,
        "status": EventStatus.SCHEDULED,
        "source": "test",
        "source_url": "https://a.example.com/x",
        "period": "2026-11",
    }
    data.update(kw)
    return CalendarEventIn(**data)  # type: ignore[arg-type]


def test_events_upsert_keeps_actuals_and_released_status(store, sf):
    when = NOW + timedelta(days=1)
    store.upsert_events([ev("US_CPI", when)])
    ((event_id, *_),) = store.pending_events(["US_CPI"], NOW, NOW + timedelta(days=2))
    store.set_values(event_id, actual=Decimal("0.3"), previous=Decimal("0.4"), released=True)
    store.upsert_events([ev("US_CPI", when, title="US CPI (2026-11) renamed")])  # daily ICS refresh
    with sf() as s:
        row = s.scalars(select(db.CalendarEvent)).one()
    assert (row.actual, row.previous, row.status, row.title) == (
        Decimal("0.3000"),
        Decimal("0.4000"),
        "released",
        "US CPI (2026-11) renamed",
    )
    assert store.pending_events(["US_CPI"], NOW, NOW + timedelta(days=2)) == []


def test_upcoming_events_and_high_events(store, sf):
    store.upsert_events(
        [
            ev("US_CPI", NOW + timedelta(days=2)),
            ev("IN_WPI", NOW + timedelta(days=3), impact=Impact.MEDIUM, country="IN"),
            ev("US_OLD", NOW - timedelta(days=2)),
            ev("FAR", NOW + timedelta(days=40)),
        ]
    )
    with sf() as s:
        assert [e.event_key for e in query.upcoming_events(s, now=NOW)] == ["US_CPI"]
        assert [
            e.event_key for e in query.upcoming_events(s, now=NOW, min_impact=Impact.MEDIUM)
        ] == ["US_CPI", "IN_WPI"]
        assert [
            e.event_key
            for e in query.upcoming_events(s, now=NOW, min_impact=Impact.LOW, country="IN")
        ] == ["IN_WPI"]
        with pytest.raises(ValueError):
            query.upcoming_events(s, country="XX")
    assert {
        h.event_key for h in store.high_events(NOW - timedelta(days=3), NOW + timedelta(days=3))
    } == {"US_CPI", "US_OLD"}


def test_manual_calendar_loads_into_db(store):
    assert store.upsert_events(load_manual_calendar()) >= 10


def test_record_fetch_tracks_failures_and_validators(store, sf):
    run = FetchRunRecord("media", NOW, 120, "error", FetchStats(), "timeout")
    store.record_fetch(run, None)
    store.record_fetch(run, None)
    with sf() as s:
        health = {h.key: h for h in query.source_health(s)}
    assert health["media"].consecutive_failures == 2 and health["media"].last_error == "timeout"
    store.record_fetch(
        FetchRunRecord("media", NOW, 80, "ok", FetchStats(fetched=3, new=3)),
        SourceState('"v2"', None),
    )
    assert store.source_state("media") == SourceState('"v2"', None)
    with sf() as s:
        assert query.source_health(s)[0].consecutive_failures == 0


def test_prune_retention(store, sf):
    store.ingest("media", [tagged("Some headline long enough to keep", "https://a.example.com/1")])
    old = NOW - timedelta(days=40)
    store.record_fetch(FetchRunRecord("media", old, 1, "ok", FetchStats()), None)
    store.record_fetch(FetchRunRecord("media", NOW, 1, "ok", FetchStats()), None)
    with sf.begin() as s:
        s.execute(text("UPDATE news.raw_items SET fetched_at = :t"), {"t": old})
    assert store.prune(NOW, raw_days=30, runs_days=14) == (1, 1)
    with sf() as s:
        assert len(query.latest_news(s)) == 1  # items themselves are kept


def test_overnight_digest(store, sf):
    store.ingest(
        "media",
        [
            tagged(
                "RBI hikes repo rate by fifty basis points",
                "https://a.example.com/1",
                impact=Impact.HIGH,
            ),
            tagged(
                "Crude oil prices jump as OPEC+ extends cuts",
                "https://a.example.com/2",
                impact=Impact.MEDIUM,
                minutes=1,
            ),
            tagged("Sensex and Nifty end flat ahead of data", "https://a.example.com/3", minutes=2),
        ],
    )
    store.upsert_events([ev("US_CPI", NOW + timedelta(hours=20))])
    with sf() as s:
        d = query.overnight_digest(s, now=NOW + timedelta(hours=1), since=NOW - timedelta(hours=1))
    assert ([r.url[-1] for r in d.high], [r.url[-1] for r in d.medium], d.low_count) == (
        ["1"],
        ["2"],
        1,
    )
    assert [e.event_key for e in d.upcoming] == ["US_CPI"]
    assert d.to_dict()["high"][0]["impact"] == "high"


def test_no_rows_written_outside_news_schema(engine):
    with engine.connect() as conn:
        tables = (
            conn.execute(
                text("SELECT table_name FROM information_schema.tables WHERE table_schema='public'")
            )
            .scalars()
            .all()
        )
    assert not set(tables) & {"items", "sources", "calendar_events"}


def test_utc_round_trip(store, sf):
    store.ingest(
        "media", [tagged("Timezone check headline with enough words", "https://a.example.com/tz")]
    )
    with sf() as s:
        (rec,) = query.latest_news(s)
    assert rec.published_at == NOW and rec.published_at.utcoffset() == timedelta(0)
    assert rec.published_at.astimezone(UTC) == datetime(2026, 12, 5, 6, 0, tzinfo=UTC)

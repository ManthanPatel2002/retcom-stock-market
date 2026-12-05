from dataclasses import replace
from datetime import timedelta

from conftest import NOW, MemoryStore

from retcom_market.news.dedup import RecentItem, decide, similarity
from retcom_market.news.models import Category, Impact, NewsItem, Region, TaggedItem, Tags
from retcom_market.news.normalize import url_hash
from retcom_market.news.store import ingest_batch


def item(title: str, url: str, tier: int = 3, minutes: int = 0) -> TaggedItem:
    news = NewsItem(
        source_key="s",
        external_id=url,
        url=url,
        url_hash=url_hash(url),
        title=title,
        summary="",
        published_at=NOW + timedelta(minutes=minutes),
        published_estimated=False,
        fetched_at=NOW,
        region=Region.IN,
        tier=tier,
    )
    return TaggedItem(news, Tags((Category.MARKETS_GENERAL,), Impact.LOW, "default"))


def test_similar_titles_score_high():
    a = "RBI hikes repo rate by 50 bps to 6%, surprises markets"
    b = "RBI hikes repo rate by 50 bps to 6% — surprises markets"
    assert similarity(a, b) >= 90


def test_short_titles_need_exact_match():
    assert similarity("Markets close", "Markets close higher") == 0.0
    assert similarity("Sensex today", "Sensex today") == 100.0


def test_subset_title_with_big_length_gap_is_not_duplicate():
    assert (
        similarity(
            "RBI hikes repo rate",
            "RBI hikes repo rate; banks, NBFCs, realty and autos react across sectors",
        )
        == 0.0
    )


def test_decide_links_to_existing_primary():
    recent = [RecentItem(7, "Infosys bags $500 million deal from European bank", 3, NOW)]
    d = decide("Infosys bags $500 million deal from a European bank", 3, NOW, recent)
    assert d.duplicate_of == 7 and d.demote is None


def test_decide_prefers_lower_tier_as_primary():
    recent = [RecentItem(7, "Federal Reserve issues FOMC statement on rates today", 3, NOW)]
    d = decide("Federal Reserve issues FOMC statement on rates today", 1, NOW, recent)
    assert d.demote == 7 and d.duplicate_of is None


def test_decide_ignores_items_outside_window():
    recent = [
        RecentItem(
            7, "Infosys bags $500 million deal from European bank", 3, NOW - timedelta(days=3)
        )
    ]
    assert (
        decide("Infosys bags $500 million deal from European bank", 3, NOW, recent).duplicate_of
        is None
    )


def test_ingest_batch_exact_url_and_title_duplicates():
    store = MemoryStore()
    batch = [
        item("Infosys bags $500 million deal from European bank", "https://a.example.com/1"),
        item(
            "Infosys bags $500 million deal from European bank", "https://a.example.com/1"
        ),  # same URL
        item("Infosys bags $500 mn deal from European bank", "https://b.example.com/9", minutes=5),
    ]
    assert ingest_batch(store, batch) == (2, 1)
    assert store.dup_of == {1: None, 2: 1}


def test_ingest_batch_demotes_media_copy_when_official_arrives():
    store = MemoryStore()
    ingest_batch(
        store,
        [item("Federal Reserve issues FOMC statement after meeting", "https://m.example.com/1")],
    )
    new, dups = ingest_batch(
        store,
        [
            item(
                "Federal Reserve issues FOMC statement after meeting",
                "https://fed.example.gov/1",
                tier=1,
                minutes=2,
            )
        ],
    )
    assert (new, dups) == (1, 1)
    assert store.dup_of == {1: 2, 2: None}


def test_ingest_empty_batch():
    assert ingest_batch(MemoryStore(), []) == (0, 0)


def test_replace_keeps_frozen_items():
    t = item("A long enough headline here", "https://a.example.com/x")
    assert replace(t.item, title="B").title == "B"

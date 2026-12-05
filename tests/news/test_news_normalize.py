from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import pytest
from conftest import NOW, fixture_bytes, make_source

from retcom_market.news.connectors import RssConnector
from retcom_market.news.normalize import (
    NormalizeError,
    canonical_url,
    normalize,
    parse_published,
    to_plain_text,
    url_hash,
)

IST = ZoneInfo("Asia/Kolkata")
NY = ZoneInfo("America/New_York")


def test_html_is_stripped_and_script_content_dropped():
    text = to_plain_text("<p>Rate <b>up</b> &amp; more</p><script>alert(1)</script>", 100)
    assert text == "Rate up & more"


def test_escaped_html_in_description_becomes_text_once():
    assert (
        to_plain_text("&lt;p&gt;Draft &amp;amp; framework&lt;/p&gt;", 100)
        == "<p>Draft &amp; framework</p>"
    )


def test_plain_text_truncates_with_ellipsis():
    assert to_plain_text("a" * 50, 10) == "a" * 9 + "…"


def test_canonical_url_drops_tracking_and_fragment():
    url = "HTTPS://News.Example.com/a/b.cms?utm_source=rss&id=7&fbclid=x#top"
    assert canonical_url(url) == "https://news.example.com/a/b.cms?id=7"


@pytest.mark.parametrize("bad", ["javascript:alert(1)", "ftp://x.example.com/a", "https://"])
def test_canonical_url_rejects_non_http(bad):
    with pytest.raises(NormalizeError):
        canonical_url(bad)


def test_url_hash_is_stable_sha256():
    assert url_hash("https://a.example.com/") == url_hash("https://a.example.com/")
    assert len(url_hash("x")) == 64


@pytest.mark.parametrize(
    ("raw", "tz", "expected"),
    [
        (
            "Fri, 04 Dec 2026 10:00:00",
            IST,
            datetime(2026, 12, 4, 4, 30, tzinfo=UTC),
        ),  # RBI: naive = IST
        ("Thu, 10 Dec 2026  08:30:00 -0500", NY, datetime(2026, 12, 10, 13, 30, tzinfo=UTC)),
        ("Thu, 3 Dec 2026  09:00:00 EST", NY, datetime(2026, 12, 3, 14, 0, tzinfo=UTC)),
        ("Wed, 9 Dec 2026 19:00:00 GMT", UTC, datetime(2026, 12, 9, 19, 0, tzinfo=UTC)),
        ("2026-12-04T13:15:00Z", UTC, datetime(2026, 12, 4, 13, 15, tzinfo=UTC)),
    ],
)
def test_parse_published_formats(raw, tz, expected):
    fetched = datetime(2026, 12, 11, tzinfo=UTC)
    assert parse_published(raw, tz, fetched) == (expected, False)


def test_date_only_uses_fetch_time_capped_at_day_end():
    fetched_same_day = datetime(2026, 12, 4, 12, 0, tzinfo=UTC)  # 17:30 IST on 4 Dec
    assert parse_published("04 Dec, 2026 +0530", IST, fetched_same_day) == (fetched_same_day, True)
    later = datetime(2026, 12, 6, tzinfo=UTC)
    value, estimated = parse_published("04 Dec, 2026 +0530", IST, later)
    assert estimated and value == datetime(2026, 12, 4, 23, 59, 59, tzinfo=IST).astimezone(UTC)


@pytest.mark.parametrize("raw", [None, "", "not a date", "Mon, 01 Jan 1990 00:00:00 GMT"])
def test_missing_garbage_or_ancient_dates_fall_back_to_fetch_time(raw):
    assert parse_published(raw, UTC, NOW) == (NOW, True)


def test_future_date_is_clamped():
    assert parse_published("Fri, 01 Jan 2027 00:00:00 GMT", UTC, NOW) == (NOW, True)


def test_normalize_rbi_item():
    entry = RssConnector().parse(fixture_bytes("rss_rbi.xml")).entries[0]
    item = normalize(entry, make_source(key="rbi_press", tier=1), NOW)
    assert item.title.startswith("Monetary Policy Statement")
    assert "alert" not in item.summary and "<" not in item.summary
    assert item.published_at == datetime(2026, 12, 4, 4, 30, tzinfo=UTC)
    assert item.tier == 1 and item.region.value == "IN"


def test_normalize_drops_summary_equal_to_title():
    entry = RssConnector().parse(fixture_bytes("rss_sebi.xml")).entries[0]
    assert normalize(entry, make_source(), NOW).summary == ""


def test_normalize_requires_aware_fetch_time():
    entry = RssConnector().parse(fixture_bytes("rss_sebi.xml")).entries[0]
    with pytest.raises(NormalizeError):
        normalize(entry, make_source(), datetime(2026, 12, 5))

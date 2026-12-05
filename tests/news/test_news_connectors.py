import pytest
from conftest import fixture_bytes

from retcom_market.news.connectors import RssConnector, connector_for
from retcom_market.news.connectors.base import MAX_ENTRIES_PER_FEED, ParseError


def parse(name: str):
    return RssConnector().parse(fixture_bytes(name))


def test_rbi_feed_keeps_valid_items_and_counts_invalid():
    result = parse("rss_rbi.xml")
    assert len(result.entries) == 2
    assert result.invalid == 2  # empty title + javascript: link
    first = result.entries[0]
    assert first.external_id == first.link  # no guid → link
    assert first.published_raw == "Fri, 04 Dec 2026 10:00:00"
    assert "<table" in first.summary_html  # raw until normalised


def test_fed_feed_reads_guid_and_category():
    result = parse("rss_fed.xml")
    assert [e.raw_categories for e in result.entries] == [
        ("Monetary Policy",),
        ("Other Announcements",),
    ]
    assert result.entries[0].external_id.endswith("monetary20261209a.htm")


def test_media_feed_ignores_enclosures():
    result = parse("rss_media.xml")
    assert len(result.entries) == 3
    assert result.entries[1].raw_categories == ("Gold & Silver",)


def test_atom_uses_alternate_link_and_updated():
    (entry,) = parse("atom.xml").entries
    assert entry.link == "https://www.ecb.example.org/press/pr/date/2026/html/sample.en.html"
    assert entry.published_raw == "2026-12-17T13:15:00Z"
    assert entry.external_id == "urn:uuid:1"


@pytest.mark.parametrize("name", ["xxe.xml", "billion_laughs.xml", "malformed.xml", "not_feed.xml"])
def test_hostile_or_broken_documents_are_rejected(name):
    with pytest.raises(ParseError):
        parse(name)


def test_entry_cap():
    items = "".join(
        f"<item><title>t{i}</title><link>https://a.example.com/{i}</link></item>"
        for i in range(MAX_ENTRIES_PER_FEED + 50)
    )
    body = f"<rss><channel>{items}</channel></rss>".encode()
    assert len(RssConnector().parse(body).entries) == MAX_ENTRIES_PER_FEED


def test_oversized_field_is_invalid_not_fatal():
    long_title = "x" * 3000
    body = (
        f"<rss><channel><item><title>{long_title}</title><link>https://a.example.com/1</link></item>"
        "<item><title>ok</title><link>https://a.example.com/2</link></item></channel></rss>"
    ).encode()
    result = RssConnector().parse(body)
    assert (len(result.entries), result.invalid) == (1, 1)


def test_connector_for_unknown_kind():
    with pytest.raises(ValueError):
        connector_for("scrape")

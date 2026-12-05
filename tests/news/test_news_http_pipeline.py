from datetime import UTC, datetime

import httpx
import pytest
from conftest import NOW, MemoryStore, fixture_bytes, make_source

from retcom_market.news.config import HttpConfig
from retcom_market.news.http import Fetcher, FetchError, make_client
from retcom_market.news.models import Category, HighEvent, Impact
from retcom_market.news.pipeline import SourceFailed, SourcePoller
from retcom_market.news.store import SourceState

CFG = HttpConfig(min_host_spacing_s=0.0, max_bytes=50_000)


def fetcher_for(handler) -> Fetcher:
    return Fetcher(make_client(CFG, transport=httpx.MockTransport(handler)), CFG)


async def test_conditional_get_sends_validators_and_handles_304():
    seen: dict[str, str | None] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["inm"] = request.headers.get("if-none-match")
        seen["ims"] = request.headers.get("if-modified-since")
        seen["ua"] = request.headers.get("user-agent")
        return httpx.Response(304)

    result = await fetcher_for(handler).get(
        "https://a.example.com/rss", etag='"abc"', last_modified="Fri"
    )
    assert result.not_modified and result.etag == '"abc"'
    assert seen == {"inm": '"abc"', "ims": "Fri", "ua": "retcom-newsbot/0.1"}


async def test_success_returns_body_and_validators():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, content=b"<rss/>", headers={"etag": "v1", "last-modified": "Sat"}
        )

    result = await fetcher_for(handler).get("https://a.example.com/rss")
    assert (result.body, result.etag, result.last_modified) == (b"<rss/>", "v1", "Sat")


@pytest.mark.parametrize(
    ("response", "kind"),
    [
        (httpx.Response(403), "http_403"),
        (httpx.Response(500), "http_500"),
        (httpx.Response(200, content=b"x" * 60_000), "too_large"),
        (httpx.Response(200, content=b"x", headers={"content-length": "999999"}), "too_large"),
    ],
)
async def test_http_errors_map_to_safe_kinds(response, kind):
    with pytest.raises(FetchError) as exc:
        await fetcher_for(lambda request: response).get("https://a.example.com/rss")
    assert exc.value.kind == kind


async def test_timeout_and_network_errors():
    def timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    def broken(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    with pytest.raises(FetchError, match="timeout"):
        await fetcher_for(timeout).get("https://a.example.com/rss")
    with pytest.raises(FetchError, match="network"):
        await fetcher_for(broken).get("https://a.example.com/rss")


async def test_plain_http_is_refused():
    with pytest.raises(FetchError, match="scheme_not_https"):
        await fetcher_for(lambda r: httpx.Response(200)).get("http://a.example.com/rss")


async def test_post_json():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST" and b"seriesid" in request.content
        return httpx.Response(200, content=b"{}")

    assert (
        await fetcher_for(handler).post_json("https://api.example.com/x", {"seriesid": ["A"]})
        == b"{}"
    )


async def test_same_host_requests_are_spaced():
    clock = {"t": 100.0}
    sleeps: list[float] = []
    cfg = HttpConfig(min_host_spacing_s=2.0)
    fetcher = Fetcher(
        make_client(
            cfg, transport=httpx.MockTransport(lambda r: httpx.Response(200, content=b"x"))
        ),
        cfg,
        clock=lambda: clock["t"],
    )
    import retcom_market.news.http as http_mod

    async def fake_sleep(s: float) -> None:
        sleeps.append(s)

    original = http_mod.asyncio.sleep
    http_mod.asyncio.sleep = fake_sleep  # type: ignore[assignment]
    try:
        await fetcher.get("https://a.example.com/1")
        await fetcher.get("https://a.example.com/2")
        await fetcher.get("https://b.example.com/1")
    finally:
        http_mod.asyncio.sleep = original  # type: ignore[assignment]
    assert sleeps == [2.0]


# ---------- pipeline ----------


async def test_poll_stores_tagged_items_and_records_run(symbols):
    store = MemoryStore()
    store.events = [HighEvent("US_CPI", Category.INFLATION, NOW)]
    fetcher = fetcher_for(
        lambda r: httpx.Response(
            200, content=fixture_bytes("rss_media.xml"), headers={"etag": "e1"}
        )
    )
    poller = SourcePoller(fetcher, store, symbols, now=lambda: NOW)
    stats = await poller.poll(make_source())
    assert (stats.fetched, stats.new, stats.duplicates, stats.invalid) == (3, 3, 0, 0)
    impacts = {t.item.title[:12]: t.tags.impact for t in store.items.values()}
    assert impacts["Infosys bags"] is Impact.MEDIUM
    assert store.runs[-1].status == "ok"
    assert store.states["sample"] == SourceState("e1", None)
    first = next(t for t in store.items.values() if t.item.title.startswith("Infosys"))
    assert first.item.url.endswith("1.cms?id=7")  # tracking stripped


async def test_second_poll_inserts_nothing_new(symbols):
    store = MemoryStore()
    fetcher = fetcher_for(lambda r: httpx.Response(200, content=fixture_bytes("rss_media.xml")))
    poller = SourcePoller(fetcher, store, symbols, now=lambda: NOW)
    await poller.poll(make_source())
    stats = await poller.poll(make_source())
    assert stats.new == 0 and len(store.items) == 3


async def test_poll_not_modified(symbols):
    store = MemoryStore()
    store.states["sample"] = SourceState("e1", None)
    poller = SourcePoller(
        fetcher_for(lambda r: httpx.Response(304)), store, symbols, now=lambda: NOW
    )
    stats = await poller.poll(make_source())
    assert stats.not_modified and store.runs[-1].status == "not_modified"


async def test_stale_items_are_skipped(symbols):
    store = MemoryStore()
    later = datetime(2027, 3, 1, tzinfo=UTC)
    poller = SourcePoller(
        fetcher_for(lambda r: httpx.Response(200, content=fixture_bytes("rss_media.xml"))),
        store,
        symbols,
        now=lambda: later,
    )
    stats = await poller.poll(make_source())
    assert (stats.new, stats.stale) == (0, 3)


@pytest.mark.parametrize(
    ("response", "kind"),
    [
        (httpx.Response(403), "http_403"),
        (httpx.Response(200, content=fixture_bytes("xxe.xml")), "parse:"),
    ],
)
async def test_poll_failure_is_recorded_and_raised(symbols, response, kind):
    store = MemoryStore()
    poller = SourcePoller(fetcher_for(lambda r: response), store, symbols, now=lambda: NOW)
    with pytest.raises(SourceFailed) as exc:
        await poller.poll(make_source())
    assert exc.value.kind.startswith(kind)
    assert store.runs[-1].status == "error" and store.runs[-1].error_type.startswith(kind)
    assert store.items == {}

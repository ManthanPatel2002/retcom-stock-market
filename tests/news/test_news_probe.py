import httpx
import pytest

from retcom_market.news.cli import probe_sources
from retcom_market.news.config import HttpConfig, SourceConfig
from retcom_market.news.http import Fetcher, make_client
from retcom_market.news.models import Region


def _src(key: str) -> SourceConfig:
    return SourceConfig(
        key=key,
        name=key,
        kind="rss",
        url=f"https://example.test/{key}.xml",
        region=Region("IN"),
        tier=1,
        interval_s=600,
        enabled=False,
    )


def _handler(request: httpx.Request) -> httpx.Response:
    path = request.url.path
    if path == "/ok.xml":
        return httpx.Response(200, content=b"<?xml version='1.0'?><rss><channel/></rss>")
    if path == "/html.xml":
        return httpx.Response(200, content=b"<html>blocked page</html>")
    if path == "/forbidden.xml":
        return httpx.Response(403)
    raise httpx.ConnectTimeout("timeout", request=request)


@pytest.mark.asyncio
async def test_probe_reports_each_source_without_retrying():
    cfg = HttpConfig(min_host_spacing_s=0)
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        return _handler(request)

    async with make_client(cfg, httpx.MockTransport(handler)) as client:
        res = await probe_sources(
            [_src("ok"), _src("html"), _src("forbidden"), _src("slow")], Fetcher(client, cfg)
        )
    assert [r["reachable"] for r in res] == [True, False, False, False]
    assert [r["error"] for r in res] == ["", "not_a_feed", "http_403", "timeout"]
    assert len(calls) == 4  # one request per source, no retries

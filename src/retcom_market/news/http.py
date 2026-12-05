"""Polite async HTTP: timeouts, size cap, conditional GET, per-host spacing."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable
from dataclasses import dataclass

import httpx

from retcom_market.news.config import HttpConfig


class FetchError(Exception):
    """A fetch failed. ``kind`` is a short, log-safe code (never a URL or secret)."""

    def __init__(self, kind: str) -> None:
        super().__init__(kind)
        self.kind = kind


@dataclass(frozen=True, slots=True)
class FetchResult:
    not_modified: bool
    body: bytes
    etag: str | None
    last_modified: str | None


def make_client(
    cfg: HttpConfig, transport: httpx.AsyncBaseTransport | None = None
) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        timeout=httpx.Timeout(cfg.timeout_s),
        follow_redirects=True,
        max_redirects=3,
        headers={"User-Agent": cfg.user_agent},
        transport=transport,
    )


class Fetcher:
    def __init__(
        self,
        client: httpx.AsyncClient,
        cfg: HttpConfig,
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._client = client
        self._max_bytes = cfg.max_bytes
        self._spacing = cfg.min_host_spacing_s
        self._clock = clock
        self._locks: dict[str, asyncio.Lock] = {}
        self._last: dict[str, float] = {}

    async def _throttle(self, host: str) -> None:
        last = self._last.get(host)
        if last is not None:
            wait = last + self._spacing - self._clock()
            if wait > 0:
                await asyncio.sleep(wait)

    def _lock(self, url: str) -> tuple[str, asyncio.Lock]:
        parsed = httpx.URL(url)
        if parsed.scheme != "https":
            raise FetchError("scheme_not_https")
        host = parsed.host
        return host, self._locks.setdefault(host, asyncio.Lock())

    async def _read_capped(self, resp: httpx.Response) -> bytes:
        declared = resp.headers.get("content-length")
        if declared is not None and declared.isdigit() and int(declared) > self._max_bytes:
            raise FetchError("too_large")
        buf = bytearray()
        async for chunk in resp.aiter_bytes():
            buf.extend(chunk)
            if len(buf) > self._max_bytes:
                raise FetchError("too_large")
        return bytes(buf)

    async def get(
        self, url: str, *, etag: str | None = None, last_modified: str | None = None
    ) -> FetchResult:
        host, lock = self._lock(url)
        headers: dict[str, str] = {}
        if etag:
            headers["If-None-Match"] = etag
        if last_modified:
            headers["If-Modified-Since"] = last_modified
        async with lock:
            await self._throttle(host)
            try:
                async with self._client.stream("GET", url, headers=headers) as resp:
                    if resp.status_code == 304:
                        return FetchResult(True, b"", etag, last_modified)
                    if resp.status_code != 200:
                        raise FetchError(f"http_{resp.status_code}")
                    body = await self._read_capped(resp)
                    return FetchResult(
                        False, body, resp.headers.get("etag"), resp.headers.get("last-modified")
                    )
            except httpx.TimeoutException as exc:
                raise FetchError("timeout") from exc
            except httpx.TooManyRedirects as exc:
                raise FetchError("too_many_redirects") from exc
            except httpx.HTTPError as exc:
                raise FetchError("network") from exc
            finally:
                self._last[host] = self._clock()

    async def post_json(self, url: str, payload: dict[str, object]) -> bytes:
        host, lock = self._lock(url)
        async with lock:
            await self._throttle(host)
            try:
                async with self._client.stream("POST", url, json=payload) as resp:
                    if resp.status_code != 200:
                        raise FetchError(f"http_{resp.status_code}")
                    return await self._read_capped(resp)
            except httpx.TimeoutException as exc:
                raise FetchError("timeout") from exc
            except httpx.HTTPError as exc:
                raise FetchError("network") from exc
            finally:
                self._last[host] = self._clock()

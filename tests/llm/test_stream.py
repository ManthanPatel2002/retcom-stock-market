"""The streamed OpenRouter call against a fake transport: chunks, errors before and inside the
stream, and no key without a request."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import httpx
import pytest
from pydantic import SecretStr

from retcom_market.llm.config import default_cfg
from retcom_market.llm.errors import LlmError
from retcom_market.llm.openrouter import OpenRouter

BODY = {"models": ["a/b:free"], "messages": [{"role": "user", "content": "hi"}]}


def sse(*chunks: Any) -> httpx.Response:
    lines = [": OPENROUTER PROCESSING", ""]
    for c in chunks:
        lines += [f"data: {c if isinstance(c, str) else json.dumps(c)}", ""]
    return httpx.Response(200, text="\n".join([*lines, "data: [DONE]", ""]))


def run(reply: httpx.Response | Exception, key: str | None = "k") -> tuple[list[Any], list[Any]]:
    seen: list[httpx.Request] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        if isinstance(reply, Exception):
            raise reply
        return reply

    cl = OpenRouter(
        default_cfg().openrouter,
        SecretStr(key) if key else None,
        async_transport=httpx.MockTransport(handler),
    )

    async def go() -> list[Any]:
        return [c async for c in cl.stream(dict(BODY))]

    return asyncio.run(go()), seen


def test_chunks_arrive_without_comments_and_with_our_provider_rules() -> None:
    chunks, seen = run(sse({"id": "1"}, {"id": "2"}))
    assert [c["id"] for c in chunks] == ["1", "2"]
    sent = json.loads(seen[0].content)
    assert sent["stream"] is True and sent["provider"]["require_parameters"] is True
    assert seen[0].headers["authorization"] == "Bearer k"


@pytest.mark.parametrize(
    ("reply", "code"),
    [
        (httpx.Response(401, json={}), "auth"),
        (httpx.Response(429, headers={"Retry-After": "1"}, json={}), "rate_limited"),
        (httpx.Response(503, json={}), "provider_error"),
        (sse({"id": "1"}, {"error": {"code": 429, "message": "x"}}), "rate_limited"),
        (sse({"error": {"code": "odd"}}), "provider_error"),
        (sse("{not json"), "provider_error"),
        (sse("[1]"), "provider_error"),
        (httpx.ReadTimeout("t"), "timeout"),
        (httpx.ConnectError("c"), "connection"),
    ],
)
def test_failures_have_stable_codes(reply: Any, code: str) -> None:
    with pytest.raises(LlmError) as e:
        run(reply)
    assert e.value.code == code


def test_no_key_means_no_request() -> None:
    with pytest.raises(LlmError) as e:
        run(sse(), key=None)
    assert e.value.code == "not_configured"

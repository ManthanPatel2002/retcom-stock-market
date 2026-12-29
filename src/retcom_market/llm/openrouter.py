"""Thin OpenRouter HTTP client: the model catalogue, one chat completion with JSON-schema output
(research) and one streamed completion (the advisor chat). No retries, no routing, no storage here
(``router.py`` does those).

OpenRouter can answer HTTP 200 with an ``error`` in the body, so every body is checked. Errors
become ``LlmError`` codes; response bodies and the key are never logged or put in messages."""

from __future__ import annotations

import copy
import json
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any, NoReturn

import httpx
from pydantic import BaseModel, ConfigDict, Field, SecretStr, ValidationError

from retcom_market.llm.config import ProviderCfg
from retcom_market.llm.errors import Code, LlmError

MAX_BODY = 4 * 1024 * 1024
MAX_CATALOG = 16 * 1024 * 1024


@dataclass(frozen=True)
class CatalogModel:
    id: str
    context_length: int
    free: bool
    structured: bool
    tools: bool


@dataclass(frozen=True)
class Reply:
    text: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    cost_usd: Decimal | None


class RateLimited(LlmError):
    """429 with the wait the provider asked for, when it named one."""

    def __init__(self, reset_ms: int | None, retry_after_s: int | None) -> None:
        super().__init__("rate_limited", 429)
        self.reset_ms, self.retry_after_s = reset_ms, retry_after_s


class _Loose(BaseModel):
    model_config = ConfigDict(extra="ignore")


class _Usage(_Loose):
    prompt_tokens: int = Field(default=0, ge=0)
    completion_tokens: int = Field(default=0, ge=0)
    cost: float | None = None


class _Message(_Loose):
    content: str | None = None


class _Choice(_Loose):
    message: _Message = _Message()
    finish_reason: str | None = None
    error: Any = None


class _Body(_Loose):
    model: str = ""
    choices: list[_Choice] = []
    usage: _Usage = _Usage()
    error: Any = None


def strict_schema(model: type[BaseModel]) -> dict[str, Any]:
    """The model's JSON schema with ``$ref`` inlined, every property required and no extra keys:
    the subset all strict-output providers accept. Length and range limits are left out here and
    enforced by pydantic on the answer."""
    raw = model.model_json_schema()
    defs = raw.pop("$defs", {})
    drop = {"title", "default", "minLength", "maxLength", "pattern", "minItems", "maxItems",
            "minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "format", "multipleOf",
            "uniqueItems", "examples"}  # fmt: skip

    def walk(x: Any, depth: int = 0) -> Any:
        if depth > 30:
            raise ValueError("schema too deep")
        if isinstance(x, list):
            return [walk(i, depth + 1) for i in x]
        if not isinstance(x, dict):
            return x
        if "$ref" in x:
            return walk(copy.deepcopy(defs[x["$ref"].rsplit("/", 1)[-1]]), depth + 1)
        out: dict[str, Any] = {}
        for k, v in x.items():
            if k == "properties":  # keys here are field names, not schema keywords
                out[k] = {n: walk(p, depth + 1) for n, p in v.items()}
            elif k not in drop:
                out[k] = walk(v, depth + 1)
        if out.get("type") == "object" and "properties" in out:
            out["additionalProperties"] = False
            out["required"] = list(out["properties"])
        return out

    result: dict[str, Any] = walk(raw)
    return result


def _code_for(status: int) -> Code:
    if status in (401, 403):
        return "auth"
    if status == 402:
        return "budget"
    if status == 408:
        return "timeout"
    if status == 429:
        return "rate_limited"
    if status in (400, 404, 413, 422):
        return "bad_request"
    return "provider_error"


def _int(v: str | None) -> int | None:
    try:
        return None if v is None else int(float(v))
    except ValueError:
        return None


def raise_for(status: int, headers: httpx.Headers) -> NoReturn:
    if status == 429:
        raise RateLimited(_int(headers.get("X-RateLimit-Reset")), _int(headers.get("Retry-After")))
    raise LlmError(_code_for(status), status)


def error_status(err: Any) -> int:
    code = err.get("code") if isinstance(err, dict) else None
    return code if isinstance(code, int) and 400 <= code <= 599 else 502


class OpenRouter:
    def __init__(
        self,
        cfg: ProviderCfg,
        key: SecretStr | None,
        transport: httpx.BaseTransport | None = None,
        async_transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._cfg, self._key, self._transport = cfg, key, transport
        self._async_transport = async_transport

    @property
    def configured(self) -> bool:
        return self._key is not None and bool(self._key.get_secret_value().strip())

    def _auth(self) -> dict[str, str]:
        if self._key is None or not self.configured:
            raise LlmError("not_configured")
        return {"Authorization": f"Bearer {self._key.get_secret_value().strip()}"}

    def _provider_prefs(self) -> dict[str, Any]:
        return {"require_parameters": True, "data_collection": self._cfg.data_collection}

    async def stream(self, body: dict[str, Any]) -> AsyncIterator[dict[str, Any]]:
        """The JSON chunks of one streamed chat completion (``models``, ``messages``, ... in
        ``body``). An error before or inside the stream raises ``LlmError``; closing the iterator
        closes the connection, which stops the model."""
        headers = self._auth()
        payload = {**body, "stream": True, "provider": self._provider_prefs()}
        size = 0
        try:
            async with (
                httpx.AsyncClient(
                    timeout=httpx.Timeout(self._cfg.timeout_s, connect=10),
                    transport=self._async_transport,
                    follow_redirects=False,  # the key must never follow a redirect
                ) as c,
                c.stream(
                    "POST", f"{self._cfg.base_url}/chat/completions", json=payload, headers=headers
                ) as r,
            ):
                if r.status_code != 200:
                    raise_for(r.status_code, r.headers)
                async for line in r.aiter_lines():
                    size += len(line)
                    if size > MAX_BODY:
                        raise LlmError("provider_error", r.status_code)
                    data = line.removeprefix("data:").strip()
                    if not line.startswith("data:") or data == "[DONE]":
                        continue  # comments (": OPENROUTER PROCESSING") and blank lines
                    try:
                        chunk = json.loads(data)
                    except ValueError:
                        raise LlmError("provider_error", r.status_code) from None
                    if not isinstance(chunk, dict):
                        raise LlmError("provider_error", r.status_code)
                    if chunk.get("error") is not None:
                        raise_for(error_status(chunk["error"]), r.headers)
                    yield chunk
        except httpx.TimeoutException:
            raise LlmError("timeout") from None
        except httpx.HTTPError:
            raise LlmError("connection") from None

    def _client(self) -> httpx.Client:
        return httpx.Client(
            timeout=httpx.Timeout(self._cfg.timeout_s, connect=10),
            transport=self._transport,
            follow_redirects=False,  # the key must never follow a redirect to another host
        )

    def _send(self, req: httpx.Request, client: httpx.Client, limit: int) -> httpx.Response:
        try:
            r = client.send(req, stream=True)
            try:
                size, parts = 0, []
                for chunk in r.iter_bytes():
                    size += len(chunk)
                    if size > limit:
                        raise LlmError("provider_error", r.status_code)
                    parts.append(chunk)
            finally:
                r.close()
        except httpx.TimeoutException:
            raise LlmError("timeout") from None
        except httpx.HTTPError:
            raise LlmError("connection") from None
        return httpx.Response(r.status_code, headers=_plain(r.headers), content=b"".join(parts))

    def catalog(self) -> dict[str, CatalogModel]:
        """The public model list (no key needed). Bad rows are skipped."""
        with self._client() as c:
            r = self._send(c.build_request("GET", f"{self._cfg.base_url}/models"), c, MAX_CATALOG)
        if r.status_code != 200:
            raise_for(r.status_code, r.headers)
        try:
            rows = r.json()["data"]
        except (ValueError, KeyError, TypeError):
            raise LlmError("provider_error", r.status_code) from None
        out: dict[str, CatalogModel] = {}
        for m in rows if isinstance(rows, list) else []:
            try:
                price = m["pricing"]
                params = set(m.get("supported_parameters") or [])
                out[str(m["id"])] = CatalogModel(
                    id=str(m["id"]),
                    context_length=int(m.get("context_length") or 0),
                    free=Decimal(str(price["prompt"])) == 0
                    and Decimal(str(price["completion"])) == 0
                    and Decimal(str(price.get("request") or 0)) == 0,
                    structured="structured_outputs" in params,
                    tools="tools" in params,
                )
            except (KeyError, TypeError, ValueError, InvalidOperation):
                continue
        return out

    def complete(
        self,
        models: Sequence[str],
        system: str,
        user: str,
        schema_name: str,
        schema: dict[str, Any],
        max_tokens: int,
    ) -> Reply:
        headers = self._auth()
        body: dict[str, Any] = {
            "models": list(models),
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "max_tokens": max_tokens,
            "temperature": 0.2,
            "stream": False,
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": schema_name, "strict": True, "schema": schema},
            },
            "provider": self._provider_prefs(),
        }
        if self._cfg.reasoning_effort is not None:
            body["reasoning"] = {"effort": self._cfg.reasoning_effort}
        with self._client() as c:
            req = c.build_request(
                "POST",
                f"{self._cfg.base_url}/chat/completions",
                json=body,
                headers=headers,
            )
            r = self._send(req, c, MAX_BODY)
        if r.status_code != 200:
            raise_for(r.status_code, r.headers)
        try:
            b = _Body.model_validate(json.loads(r.content))
        except (ValueError, ValidationError):
            raise LlmError("provider_error", r.status_code) from None
        if b.error is not None:
            raise_for(error_status(b.error), r.headers)
        if not b.choices:
            raise LlmError("provider_error", r.status_code)
        ch = b.choices[0]
        if ch.error is not None or ch.finish_reason == "error":
            raise_for(error_status(ch.error), r.headers)
        return Reply(
            text=ch.message.content or "",
            model=b.model[:100],
            prompt_tokens=b.usage.prompt_tokens,
            completion_tokens=b.usage.completion_tokens,
            cost_usd=None if b.usage.cost is None else Decimal(str(b.usage.cost)),
        )


def _plain(h: httpx.Headers) -> dict[str, str]:
    """Headers of the decoded copy: the body is already decompressed."""
    skip = {"content-encoding", "content-length", "transfer-encoding"}
    return {k: v for k, v in h.items() if k.lower() not in skip}

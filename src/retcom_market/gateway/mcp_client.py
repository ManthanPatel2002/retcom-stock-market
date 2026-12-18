"""MCP client for the gateway (official ``mcp`` SDK; stdio and Streamable HTTP).

External MCP servers are untrusted (prompt §24, knowledge ``ai/governance/provenance-audit-and-
security.md`` §4). This wrapper enforces, in code:

- **Read-only allowlist.** A tool is callable only if the provider config lists it AND its name
  does not look like a write or brokerage action (``DENY_WORDS``). Config cannot override it.
- **Schema pin.** Tool discovery hashes the tool list (names + input schemas). If the config
  pins a hash and the server now serves something else, every call is refused until a person
  reviews the change and updates the pin.
- **Argument validation** against the tool's own JSON schema before the call.
- **Limits.** Timeout per call, maximum response size, at most ``max_pages`` pages in discovery.
- **No server-driven actions.** Sampling and elicitation requests from the server are refused
  (SDK defaults). A stdio server gets only the SDK's safe environment plus the provider's
  declared non-secret switches; never our ``.env``.
- **Untrusted output.** Results come back as data with ``untrusted=True``; nothing in them is
  ever executed or followed as an instruction.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import jsonschema  # type: ignore[import-untyped]  # MCP SDK dependency, pinned in the lock
from mcp import Client, StdioServerParameters

from retcom_market.gateway.interfaces import ProviderError
from retcom_market.gateway.resilience import cap_size, with_timeout
from retcom_market.gateway.spec import McpSpec, ProviderSpec

# A tool whose name contains one of these words (whole words: snake_case, kebab-case and
# camelCase are split) is refused, whatever the config says. Whole words, so that
# ``get_fundamentals`` passes and ``get_funds`` does not.
DENY_WORDS: frozenset[str] = frozenset(
    {
        "order", "orders", "trade", "trades", "buy", "sell", "place", "cancel", "modify", "gtt",
        "position", "positions", "holding", "holdings", "margin", "margins", "fund", "funds",
        "withdraw", "deposit", "transfer", "login", "logout", "token", "tokens", "secret",
        "secrets", "password", "credential", "credentials", "broker", "account", "accounts",
        "exec", "execute", "shell", "command", "eval", "write", "delete", "remove", "update",
        "create", "insert", "add", "set", "upload", "email", "send", "post", "pay", "payment",
    }
)  # fmt: skip
_SPLIT = re.compile(r"[^A-Za-z0-9]+|(?<=[a-z0-9])(?=[A-Z])")


@dataclass(frozen=True)
class ToolInfo:
    name: str
    description: str
    input_schema: dict[str, Any]
    read_only_hint: bool | None


@dataclass(frozen=True)
class Discovery:
    tools: tuple[ToolInfo, ...]
    sha256: str
    pinned: str | None

    @property
    def drift(self) -> bool:
        return self.pinned is not None and self.pinned != self.sha256


@dataclass(frozen=True)
class ToolResult:
    tool: str
    data: Any  # parsed JSON when the server returned JSON, else text
    text: str
    untrusted: bool = True


def schema_hash(tools: tuple[ToolInfo, ...]) -> str:
    canon = json.dumps(
        [
            {"name": t.name, "input_schema": t.input_schema}
            for t in sorted(tools, key=lambda x: x.name)
        ],
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canon.encode()).hexdigest()


def denied(tool: str) -> bool:
    words = {w.lower() for w in _SPLIT.split(tool) if w}
    return bool(words & DENY_WORDS)


def target(spec: ProviderSpec) -> StdioServerParameters | str:
    m = spec.mcp
    if m is None or not m.has_endpoint:
        raise ProviderError(spec.name, "not_configured", "no MCP endpoint")
    if m.transport == "stdio":
        return StdioServerParameters(
            command=m.command or "", args=list(m.args), env=dict(m.env) or None, cwd=m.cwd
        )
    return m.url or ""


ClientFactory = Callable[[Any], Any]  # tests pass an in-process MCPServer


class McpConnection:
    """One open connection to an MCP server. Use as ``async with McpConnection(spec) as c``."""

    def __init__(self, spec: ProviderSpec, server: Any | None = None) -> None:
        if spec.mcp is None:
            raise ProviderError(spec.name, "not_mcp")
        self.spec = spec
        self._server = server  # None -> from the spec; tests pass an in-process server
        self._client: Client | None = None
        self._discovery: Discovery | None = None

    async def __aenter__(self) -> McpConnection:
        srv = self._server if self._server is not None else target(self.spec)
        self._client = Client(srv, read_timeout_seconds=self.spec.timeout_s)
        try:
            await with_timeout(self.spec.name, self._client.__aenter__(), self.spec.timeout_s)
        except ProviderError:
            raise
        except Exception as e:  # spawn/connect failures: structured, no payloads
            raise ProviderError(
                self.spec.name, "connect_failed", type(e).__name__, retryable=True
            ) from e
        return self

    async def __aexit__(self, *exc: object) -> None:
        if self._client is not None:
            await self._client.__aexit__(None, None, None)
            self._client = None

    def _m(self) -> McpSpec:
        if self.spec.mcp is None:
            raise ProviderError(self.spec.name, "not_mcp")
        return self.spec.mcp

    def _c(self) -> Client:
        if self._client is None:
            raise ProviderError(self.spec.name, "not_connected")
        return self._client

    async def discover(self) -> Discovery:
        m = self._m()
        tools: list[ToolInfo] = []
        cursor: str | None = None
        for _ in range(m.max_pages):
            res = await with_timeout(
                self.spec.name, self._c().list_tools(cursor=cursor), self.spec.timeout_s
            )
            for t in res.tools:
                ann = t.annotations
                tools.append(
                    ToolInfo(
                        name=t.name,
                        description=(t.description or "")[:500],
                        input_schema=dict(t.input_schema or {}),
                        read_only_hint=getattr(ann, "read_only_hint", None) if ann else None,
                    )
                )
            cursor = res.next_cursor
            if not cursor:
                break
        tt = tuple(tools)
        self._discovery = Discovery(tt, schema_hash(tt), m.schema_sha256)
        return self._discovery

    @property
    def discovery(self) -> Discovery | None:
        return self._discovery

    def callable_tools(self) -> list[str]:
        d = self._discovery
        m = self._m()
        if d is None or d.drift:
            return []
        served = {t.name for t in d.tools}
        return [t for t in m.allowed_tools if t in served and not denied(t)]

    async def call(self, tool: str, args: dict[str, Any]) -> ToolResult:
        m = self._m()
        name = self.spec.name
        if denied(tool):
            raise ProviderError(name, "tool_denied", tool)
        if tool not in m.allowed_tools:
            raise ProviderError(name, "tool_not_allowed", tool)
        d = self._discovery or await self.discover()
        if d.drift:
            raise ProviderError(name, "schema_drift", "tool schemas changed; review and re-pin")
        info = next((t for t in d.tools if t.name == tool), None)
        if info is None:
            raise ProviderError(name, "tool_missing", tool)
        try:
            jsonschema.validate(args, info.input_schema)
        except jsonschema.ValidationError as e:
            raise ProviderError(name, "bad_arguments", e.message[:200]) from e
        res = await with_timeout(
            name,
            self._c().call_tool(tool, args, read_timeout_seconds=self.spec.timeout_s),
            self.spec.timeout_s,
        )
        texts = [getattr(c, "text", "") for c in res.content if getattr(c, "type", "") == "text"]
        text = "\n".join(texts)
        cap_size(name, text, self.spec.max_response_bytes)
        if res.is_error:
            raise ProviderError(name, "tool_error", text[:200])
        data: Any = res.structured_content
        if data is not None:
            cap_size(name, json.dumps(data, default=str), self.spec.max_response_bytes)
            # SDK servers wrap a primitive return as {"result": value}; many return JSON text.
            if isinstance(data, dict) and set(data) == {"result"}:
                data = data["result"]
        if data is None:
            data = text
        if isinstance(data, str):
            with contextlib.suppress(ValueError):  # plain text stays text (still untrusted)
                data = json.loads(data)
        return ToolResult(tool=tool, data=data, text=text)

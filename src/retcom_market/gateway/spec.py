"""Provider declarations (``gateway/defaults/providers.toml``), validated strictly.

Each provider declares its transport, enabled state, categories, freshness per category,
historical coverage, rate limits, daily quota, cache policy, timeouts, terms and verification
status. An MCP provider also declares its tool allowlist, the tool used per category, and the
pinned hash of its tool schemas.
"""

from __future__ import annotations

import tomllib
from datetime import date
from importlib import resources
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from retcom_market.gateway.models import Category, Freshness

Name = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{1,39}$")]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class RateLimit(_Strict):
    per_second: int | None = None
    per_minute: int | None = None
    per_hour: int | None = None


class McpSpec(_Strict):
    transport: Literal["stdio", "streamable_http"]
    command: str | None = None  # stdio: executable (absolute path or on PATH)
    args: tuple[str, ...] = ()
    cwd: str | None = None
    env: dict[str, str] = {}  # non-secret switches only (never keys or passwords)
    url: Annotated[str, Field(pattern=r"^https://")] | None = None
    allowed_tools: tuple[str, ...] = ()
    tool_for: dict[str, str] = {}  # category -> tool name
    schema_sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")] | None = None
    max_pages: Annotated[int, Field(ge=1, le=50)] = 10

    @property
    def has_endpoint(self) -> bool:
        return bool(self.command) if self.transport == "stdio" else bool(self.url)

    @model_validator(mode="after")
    def _shape(self) -> McpSpec:
        for cat, tool in self.tool_for.items():
            if tool not in self.allowed_tools:
                raise ValueError(f"tool_for[{cat}] = {tool} is not in allowed_tools")
        return self


class ProviderSpec(_Strict):
    name: Name
    title: str
    kind: Literal["local", "direct", "mcp"]
    enabled: bool = False
    priority: Annotated[int, Field(ge=0, le=1000)] = 100  # lower = tried first
    verification: Literal["verified", "unverified", "excluded"] = "unverified"
    verified_on: date | None = None
    categories: tuple[Category, ...]
    freshness: dict[str, Freshness] = {}
    history: dict[str, str] = {}  # category -> honest coverage note
    coverage: str = ""
    rate_limit: RateLimit = RateLimit()
    daily_quota: Annotated[int, Field(ge=1)] | None = None
    cache_ttl: dict[str, Annotated[int, Field(ge=0, le=86400)]] = {}
    timeout_s: Annotated[float, Field(gt=0, le=120)] = 15.0
    retry_attempts: Annotated[int, Field(ge=1, le=5)] = 2
    breaker_threshold: Annotated[int, Field(ge=1, le=20)] = 3
    breaker_reset_s: Annotated[float, Field(ge=1, le=3600)] = 120.0
    max_response_bytes: Annotated[int, Field(ge=1024, le=20_000_000)] = 2_000_000
    licence: str = ""
    terms: str
    terms_url: str = ""
    store_policy: Literal["store", "cache_only", "citations_only"] = "store"
    mcp: McpSpec | None = None

    @model_validator(mode="after")
    def _shape(self) -> ProviderSpec:
        if (self.kind == "mcp") != (self.mcp is not None):
            raise ValueError("an mcp provider needs an [mcp] table, others must not have one")
        if self.verification == "excluded" and self.enabled:
            raise ValueError("an excluded provider cannot be enabled")
        if self.kind == "mcp" and self.enabled and self.verification != "verified":
            raise ValueError("an MCP provider can only be enabled after verification")
        if self.mcp is not None and self.enabled and not self.mcp.has_endpoint:
            raise ValueError("an enabled MCP provider needs a command (stdio) or an https url")
        unknown = (set(self.freshness) | set(self.cache_ttl) | set(self.history)) - set(
            self.categories
        )
        if unknown:
            raise ValueError(f"settings for categories not served: {sorted(unknown)}")
        return self


class ProvidersFile(_Strict):
    version: Literal[1]
    providers: tuple[ProviderSpec, ...]

    @model_validator(mode="after")
    def _unique(self) -> ProvidersFile:
        names = [p.name for p in self.providers]
        if len(names) != len(set(names)):
            raise ValueError("duplicate provider names")
        return self


LOCAL_FILE = "providers.local.toml"
# What a local override may change. Terms, quotas, categories, the tool allowlist and the store
# policy stay as reviewed in the packaged file.
OVERRIDABLE = frozenset({"enabled", "priority", "verification"})
MCP_OVERRIDABLE = frozenset({"command", "args", "cwd", "url", "schema_sha256"})


def load_specs(path: Path | None = None, local: Path | None = None) -> ProvidersFile:
    """The packaged provider file, then the optional machine-local overrides
    (``<data_dir>/providers.local.toml``: ``[providers.<name>]`` tables). The merged result is
    validated again, so an override cannot enable an excluded or unverified MCP provider."""
    if path is None:
        raw = (
            resources.files("retcom_market.gateway") / "defaults" / "providers.toml"
        ).read_bytes()
    else:
        raw = path.read_bytes()
    data = tomllib.loads(raw.decode())
    if local is not None and local.is_file():
        over = tomllib.loads(local.read_text(encoding="utf-8")).get("providers", {})
        if not isinstance(over, dict):
            raise ValueError(f"{LOCAL_FILE}: expected [providers.<name>] tables")
        by_name = {p["name"]: p for p in data["providers"]}
        for name, ov in over.items():
            if name not in by_name or not isinstance(ov, dict):
                raise ValueError(f"{LOCAL_FILE}: unknown provider {name!r}")
            bad = set(ov) - OVERRIDABLE - {"mcp"}
            mcp = ov.get("mcp", {})
            bad |= {f"mcp.{k}" for k in set(mcp) - MCP_OVERRIDABLE}
            if bad:
                raise ValueError(f"{LOCAL_FILE}: {name}: not overridable: {sorted(bad)}")
            target = by_name[name]
            target.update({k: v for k, v in ov.items() if k != "mcp"})
            if mcp:
                if "mcp" not in target:
                    raise ValueError(f"{LOCAL_FILE}: {name} is not an MCP provider")
                target["mcp"] = {**target["mcp"], **mcp}
    return ProvidersFile.model_validate(data)

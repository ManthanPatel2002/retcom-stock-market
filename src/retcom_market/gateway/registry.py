"""The gateway: one entry point for every data category, with provider fallback (prompt §4).

``Gateway.fetch(category, ...)`` tries the enabled providers that serve the category, in
priority order. Each attempt goes through, in this order: circuit breaker → cache → daily quota
→ rate limit → timeout + retry. Success and failure are recorded per provider (last success,
last failure, error code, latency, reliability score) and optionally persisted through a
``StatusSink`` (``md.provider_status``). A provider that has no data for the request
(``no_data``/``not_supported``) is skipped without counting as a failure.

The result says which provider served it and every earlier attempt, for source attribution.
No provider's answer is treated as proof: callers still validate and cross-check.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Literal, Protocol

from pydantic import TypeAdapter

from retcom_market.gateway.interfaces import (
    METHOD_FOR,
    NoData,
    NotSupported,
    Provider,
    ProviderError,
)
from retcom_market.gateway.models import (
    BarSeries,
    Category,
    Flows,
    FundamentalPeriod,
    NewsItem,
    OptionChain,
    Quote,
)
from retcom_market.gateway.resilience import (
    Cache,
    CircuitBreaker,
    DailyQuota,
    MemoryCache,
    MemoryQuotaStore,
    QuotaStore,
    retry,
    with_timeout,
)
from retcom_market.gateway.spec import ProvidersFile, ProviderSpec
from retcom_market.md.ratelimit import Budget, Limiter, MemoryLimiter

log = logging.getLogger(__name__)
ADAPTERS: dict[Category, TypeAdapter[Any]] = {
    "quote": TypeAdapter(Quote),
    "bars_1d": TypeAdapter(BarSeries),
    "bars_1m": TypeAdapter(BarSeries),
    "fundamentals": TypeAdapter(list[FundamentalPeriod]),
    "news": TypeAdapter(list[NewsItem]),
    "filings": TypeAdapter(list[NewsItem]),
    "option_chain": TypeAdapter(OptionChain),
    "flows": TypeAdapter(list[Flows]),
}
State = Literal["ok", "degraded", "down", "disabled", "unverified", "excluded", "no_adapter"]


@dataclass
class ProviderStatus:
    name: str
    enabled: bool
    verification: str
    successes: int = 0
    failures: int = 0
    last_success_at: datetime | None = None
    last_failure_at: datetime | None = None
    last_error_code: str = ""
    latency_ms: float | None = None  # exponential moving average of successful calls
    breaker: str = "closed"
    quota_used: int | None = None
    tools: tuple[str, ...] = ()
    tools_sha256: str = ""
    schema_drift: bool = False

    @property
    def reliability(self) -> float:
        """Laplace-smoothed success share: 0.5 with no history, never exactly 0 or 1."""
        return (self.successes + 1) / (self.successes + self.failures + 2)

    def state(self, has_adapter: bool) -> State:
        if self.verification == "excluded":
            return "excluded"
        if not self.enabled:
            return "unverified" if self.verification != "verified" else "disabled"
        if not has_adapter:
            return "no_adapter"
        if self.breaker == "open" or self.schema_drift:
            return "down"
        if self.last_failure_at and (
            self.last_success_at is None or self.last_failure_at > self.last_success_at
        ):
            return "degraded"
        return "ok"


class StatusSink(Protocol):
    def record(self, status: ProviderStatus, state: State) -> None: ...


@dataclass(frozen=True)
class Attempt:
    provider: str
    outcome: str  # ok | cache | no_data | not_supported | <error code> | skipped:<why>


@dataclass(frozen=True)
class Fetched:
    category: Category
    value: Any
    provider: str
    from_cache: bool
    attempts: tuple[Attempt, ...]


def cache_key(provider: str, category: str, args: tuple[Any, ...], kw: Mapping[str, Any]) -> str:
    raw = json.dumps([provider, category, list(args), dict(kw)], sort_keys=True, default=str)
    return f"{provider}:{category}:" + hashlib.sha256(raw.encode()).hexdigest()[:32]


@dataclass
class Gateway:
    specs: ProvidersFile
    adapters: dict[str, Provider]
    cache: Cache = field(default_factory=MemoryCache)
    quota_store: QuotaStore = field(default_factory=MemoryQuotaStore)
    limiter: Limiter | None = None
    sink: StatusSink | None = None
    clock: Callable[[], float] = time.monotonic
    now: Callable[[], datetime] = lambda: datetime.now(UTC)
    _status: dict[str, ProviderStatus] = field(default_factory=dict)
    _breakers: dict[str, CircuitBreaker] = field(default_factory=dict)
    _quotas: dict[str, DailyQuota] = field(default_factory=dict)

    def __post_init__(self) -> None:
        budgets: dict[str, Budget] = {}
        for sp in self.specs.providers:
            rl = sp.rate_limit
            budgets[f"gw:{sp.name}"] = Budget(rl.per_second, rl.per_minute, rl.per_hour)
            self._status[sp.name] = ProviderStatus(sp.name, sp.enabled, sp.verification)
            self._breakers[sp.name] = CircuitBreaker(
                sp.breaker_threshold, sp.breaker_reset_s, clock=self.clock
            )
            self._quotas[sp.name] = DailyQuota(sp.name, sp.daily_quota, self.quota_store)
        if self.limiter is None:
            self.limiter = MemoryLimiter(budgets)

    # ── queries ────────────────────────────────────────────────────────────────────────────────
    def spec(self, name: str) -> ProviderSpec:
        for sp in self.specs.providers:
            if sp.name == name:
                return sp
        raise KeyError(name)

    def providers_for(self, category: Category) -> list[ProviderSpec]:
        return sorted(
            (
                sp
                for sp in self.specs.providers
                if sp.enabled and category in sp.categories and sp.name in self.adapters
            ),
            key=lambda sp: (sp.priority, sp.name),
        )

    def status(self, name: str) -> ProviderStatus:
        st = self._status[name]
        st.breaker = self._breakers[name].state
        return st

    async def snapshot(self) -> list[dict[str, Any]]:
        out = []
        for sp in self.specs.providers:
            st = self.status(sp.name)
            if sp.daily_quota is not None:
                st.quota_used = await self._quotas[sp.name].used()
            out.append(
                {
                    "name": sp.name,
                    "title": sp.title,
                    "kind": sp.kind,
                    "transport": sp.mcp.transport if sp.mcp else sp.kind,
                    "enabled": sp.enabled,
                    "verification": sp.verification,
                    "state": st.state(sp.name in self.adapters),
                    "categories": list(sp.categories),
                    "freshness": dict(sp.freshness),
                    "history": dict(sp.history),
                    "coverage": sp.coverage,
                    "rate_limit": sp.rate_limit.model_dump(exclude_none=True),
                    "daily_quota": sp.daily_quota,
                    "quota_used": st.quota_used,
                    "cache_ttl": dict(sp.cache_ttl),
                    "store_policy": sp.store_policy,
                    "licence": sp.licence,
                    "terms": sp.terms,
                    "terms_url": sp.terms_url,
                    "last_success_at": st.last_success_at,
                    "last_failure_at": st.last_failure_at,
                    "last_error_code": st.last_error_code,
                    "latency_ms": None if st.latency_ms is None else round(st.latency_ms, 1),
                    "reliability": round(st.reliability, 3),
                    "breaker": st.breaker,
                    "tools": list(st.tools),
                    "allowed_tools": list(sp.mcp.allowed_tools) if sp.mcp else [],
                    "schema_drift": st.schema_drift,
                }
            )
        return out

    # ── recording ──────────────────────────────────────────────────────────────────────────────
    def _persist(self, st: ProviderStatus) -> None:
        if self.sink is not None:
            try:
                self.sink.record(st, st.state(st.name in self.adapters))
            except Exception as e:  # status persistence must never break a data call
                log.warning("provider status not persisted: %s", type(e).__name__)

    def _ok(self, name: str, ms: float) -> None:
        st = self._status[name]
        st.successes += 1
        st.last_success_at = self.now()
        st.latency_ms = ms if st.latency_ms is None else 0.8 * st.latency_ms + 0.2 * ms
        self._breakers[name].success()
        st.breaker = self._breakers[name].state
        self._persist(st)

    def _fail(self, name: str, code: str) -> None:
        st = self._status[name]
        st.failures += 1
        st.last_failure_at = self.now()
        st.last_error_code = code
        self._breakers[name].failure()
        st.breaker = self._breakers[name].state
        self._persist(st)

    def set_tools(self, name: str, tools: tuple[str, ...], sha: str, drift: bool) -> None:
        st = self._status[name]
        st.tools, st.tools_sha256, st.schema_drift = tools, sha, drift
        self._persist(st)

    # ── fetch with fallback ────────────────────────────────────────────────────────────────────
    async def fetch(self, category: Category, *args: Any, **kw: Any) -> Fetched:
        method = METHOD_FOR.get(category)
        if method is None:
            raise ProviderError("gateway", "unknown_category", category)
        attempts: list[Attempt] = []
        for sp in self.providers_for(category):
            name = sp.name
            if not self._breakers[name].allow():
                attempts.append(Attempt(name, "skipped:breaker_open"))
                continue
            if self._status[name].schema_drift:
                attempts.append(Attempt(name, "skipped:schema_drift"))
                continue
            ttl = sp.cache_ttl.get(category, 0)
            key = cache_key(name, category, args, kw)
            if ttl > 0:
                hit = await self.cache.get(key)
                if hit is not None:
                    value = ADAPTERS[category].validate_python(hit)
                    attempts.append(Attempt(name, "cache"))
                    return Fetched(category, value, name, True, tuple(attempts))
            adapter = self.adapters[name]
            fn = getattr(adapter, method, None)
            if fn is None:
                attempts.append(Attempt(name, "not_supported"))
                continue
            try:
                await self._quotas[name].take()
                if self.limiter is not None:
                    await self.limiter.acquire(f"gw:{name}")
                t0 = self.clock()

                async def call(
                    fn: Any = fn, name: str = name, timeout: float = sp.timeout_s
                ) -> Any:
                    return await with_timeout(name, fn(*args, **kw), timeout)

                value = await retry(call, attempts=sp.retry_attempts)
                value = ADAPTERS[category].validate_python(value)  # output validation
            except (NoData, NotSupported) as e:
                attempts.append(Attempt(name, e.code))
                continue
            except ProviderError as e:
                if e.code != "daily_quota_exhausted":
                    self._fail(name, e.code)
                attempts.append(Attempt(name, e.code))
                continue
            except (ValueError, TypeError) as e:  # payload failed the normalized schema
                self._fail(name, "invalid_output")
                attempts.append(Attempt(name, f"invalid_output:{type(e).__name__}"))
                continue
            self._ok(name, (self.clock() - t0) * 1000)
            if ttl > 0:
                await self.cache.set(key, ADAPTERS[category].dump_python(value, mode="json"), ttl)
            attempts.append(Attempt(name, "ok"))
            return Fetched(category, value, name, False, tuple(attempts))
        raise ProviderError(
            "gateway",
            "all_providers_failed" if attempts else "no_provider",
            ", ".join(f"{a.provider}={a.outcome}" for a in attempts) or category,
        )

    async def health(self, name: str) -> dict[str, Any]:
        sp = self.spec(name)
        adapter = self.adapters.get(name)
        if adapter is None:
            return {"name": name, "ok": False, "code": "no_adapter"}
        t0 = self.clock()
        try:
            info = await with_timeout(name, adapter.health(), sp.timeout_s)
        except ProviderError as e:
            self._fail(name, e.code)
            return {"name": name, "ok": False, "code": e.code}
        except Exception as e:  # health checks report, never raise
            self._fail(name, type(e).__name__)
            return {"name": name, "ok": False, "code": type(e).__name__}
        self._ok(name, (self.clock() - t0) * 1000)
        return {"name": name, "ok": True, **info}


async def gather_health(gw: Gateway) -> list[dict[str, Any]]:
    names = [sp.name for sp in gw.specs.providers if sp.enabled and sp.name in gw.adapters]
    return list(await asyncio.gather(*(gw.health(n) for n in names)))

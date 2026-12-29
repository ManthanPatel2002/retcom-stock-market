"""Gateway: provider fallback, breaker, cache, daily quota, output validation, status, specs."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import pytest

from retcom_market.gateway.interfaces import NoData, ProviderError
from retcom_market.gateway.models import Category, InstrumentRef, Provenance, Quote
from retcom_market.gateway.registry import Gateway, gather_health
from retcom_market.gateway.resilience import CircuitBreaker, retry
from retcom_market.gateway.spec import ProvidersFile, ProviderSpec, load_specs

NOW = datetime(2026, 12, 18, 6, 0, tzinfo=UTC)
REF = InstrumentRef(exchange="NSE", symbol="INFY")


def q(provider: str, px: str = "1500") -> Quote:
    return Quote(
        instrument=REF,
        ts=NOW,
        ltp=Decimal(px),
        prov=Provenance(provider=provider, retrieved_at=NOW, freshness="delayed"),
    )


class Fake:
    def __init__(self, name: str, behaviour: list[Any]) -> None:
        self.name = name
        self.behaviour = behaviour
        self.calls = 0

    def categories(self) -> frozenset[Category]:
        return frozenset({"quote"})

    async def health(self) -> dict[str, object]:
        return {}

    async def quote(self, ref: InstrumentRef) -> Any:
        self.calls += 1
        b = self.behaviour[min(self.calls - 1, len(self.behaviour) - 1)]
        if isinstance(b, Exception):
            raise b
        return b


def sp(name: str, priority: int, **kw: Any) -> ProviderSpec:
    return ProviderSpec(
        name=name,
        title=name,
        kind="direct",
        enabled=True,
        verification="verified",
        priority=priority,
        categories=("quote",),
        terms="test",
        retry_attempts=1,
        **kw,
    )


def gw(*pairs: tuple[ProviderSpec, Fake], clock: Any = None) -> Gateway:
    specs = ProvidersFile(version=1, providers=tuple(p for p, _ in pairs))
    g = Gateway(specs, {p.name: f for p, f in pairs}, now=lambda: NOW)  # type: ignore[misc]
    if clock is not None:
        g.clock = clock
        for b in g._breakers.values():
            b.clock = clock
    return g


async def test_first_provider_wins_and_is_attributed() -> None:
    g = gw((sp("pa", 10), Fake("pa", [q("pa")])), (sp("pb", 20), Fake("pb", [q("pb")])))
    r = await g.fetch("quote", REF)
    assert r.provider == "pa" and not r.from_cache
    assert [a.outcome for a in r.attempts] == ["ok"]


async def test_fallback_on_failure_and_on_no_data() -> None:
    a = Fake("pa", [ProviderError("pa", "upstream_error")])
    b = Fake("pb", [NoData("pb", "none")])
    c = Fake("pc", [q("pc")])
    g = gw((sp("pa", 10), a), (sp("pb", 20), b), (sp("pc", 30), c))
    r = await g.fetch("quote", REF)
    assert r.provider == "pc"
    assert [(x.provider, x.outcome) for x in r.attempts] == [
        ("pa", "upstream_error"),
        ("pb", "no_data"),
        ("pc", "ok"),
    ]
    assert g.status("pa").failures == 1 and g.status("pa").last_error_code == "upstream_error"
    assert g.status("pb").failures == 0  # no data is not a failure


async def test_all_failed_is_a_structured_error() -> None:
    g = gw((sp("pa", 10), Fake("pa", [ProviderError("pa", "timeout")])))
    with pytest.raises(ProviderError) as e:
        await g.fetch("quote", REF)
    assert e.value.code == "all_providers_failed" and "pa=timeout" in e.value.detail


async def test_invalid_output_is_rejected_and_counted() -> None:
    bad = {"instrument": {"exchange": "NSE", "symbol": "INFY"}, "ts": "x", "ltp": "-1"}
    g = gw((sp("pa", 10), Fake("pa", [bad])), (sp("pb", 20), Fake("pb", [q("pb")])))
    r = await g.fetch("quote", REF)
    assert r.provider == "pb"
    assert r.attempts[0].outcome.startswith("invalid_output")
    assert g.status("pa").last_error_code == "invalid_output"


async def test_breaker_opens_and_skips_then_half_opens() -> None:
    t = [0.0]
    a = Fake("pa", [ProviderError("pa", "upstream_error")])
    g = gw(
        (sp("pa", 10, breaker_threshold=2, breaker_reset_s=60), a),
        (sp("pb", 20), Fake("pb", [q("pb")])),
        clock=lambda: t[0],
    )
    for _ in range(2):
        await g.fetch("quote", REF)
    assert g.status("pa").breaker == "open"
    r = await g.fetch("quote", REF)
    assert r.attempts[0].outcome == "skipped:breaker_open" and a.calls == 2
    t[0] = 61.0
    await g.fetch("quote", REF)
    assert a.calls == 3  # one trial call in half-open


async def test_cache_serves_repeat_calls_within_ttl() -> None:
    a = Fake("pa", [q("pa")])
    g = gw((sp("pa", 10, cache_ttl={"quote": 60}), a))
    await g.fetch("quote", REF)
    r = await g.fetch("quote", REF)
    assert r.from_cache and a.calls == 1 and isinstance(r.value, Quote)


async def test_daily_quota_refuses_before_calling() -> None:
    a = Fake("pa", [q("pa")])
    g = gw((sp("pa", 10, daily_quota=2), a))
    await g.fetch("quote", REF)
    await g.fetch("quote", REF)
    with pytest.raises(ProviderError) as e:
        await g.fetch("quote", REF)
    assert "daily_quota_exhausted" in e.value.detail and a.calls == 2
    assert g.status("pa").failures == 0  # our own quota is not the provider's failure


async def test_disabled_and_unknown_providers_are_not_used() -> None:
    a = sp("pa", 10).model_copy(update={"enabled": False})
    g = gw((a, Fake("pa", [q("pa")])))
    with pytest.raises(ProviderError) as e:
        await g.fetch("quote", REF)
    assert e.value.code == "no_provider"


async def test_snapshot_and_health() -> None:
    g = gw((sp("pa", 10), Fake("pa", [q("pa")])))
    await g.fetch("quote", REF)
    snap = await g.snapshot()
    assert snap[0]["state"] == "ok" and snap[0]["reliability"] > 0.5
    assert (await gather_health(g))[0]["ok"] is True


async def test_retry_only_retries_retryable_errors() -> None:
    n = [0]

    async def flaky() -> int:
        n[0] += 1
        if n[0] < 3:
            raise ProviderError("x", "timeout", retryable=True)
        return 7

    async def nosleep(_: float) -> None:
        return None

    assert await retry(flaky, attempts=3, sleep=nosleep) == 7
    n[0] = 0

    async def fatal() -> int:
        n[0] += 1
        raise ProviderError("x", "tool_denied")

    with pytest.raises(ProviderError):
        await retry(fatal, attempts=3, sleep=nosleep)
    assert n[0] == 1


def test_breaker_state_machine() -> None:
    t = [0.0]
    b = CircuitBreaker(threshold=1, reset_after=10, clock=lambda: t[0])
    b.failure()
    assert b.state == "open" and not b.allow()
    t[0] = 10
    assert b.state == "half_open" and b.allow()
    b.failure()
    assert b.state == "open"
    t[0] = 20
    b.success()
    assert b.state == "closed"


def test_default_providers_file_is_valid_and_external_mcp_starts_disabled() -> None:
    f = load_specs()
    by = {p.name: p for p in f.providers}
    for name in ("trademcp", "marketping", "nse_mcp", "indian_market_mcp"):
        assert by[name].kind == "mcp" and not by[name].enabled
    assert by["indian_market_mcp"].verification == "excluded"
    assert by["marketping"].daily_quota == 200
    assert by["marketping"].store_policy == "citations_only"
    assert by["trademcp"].mcp is not None
    assert by["trademcp"].mcp.env.get("TRADEMCP_ENABLE_SCREENER_IN") == "0"
    assert all(p.enabled for p in f.providers if p.kind == "local")
    raw = str(f.model_dump()).lower()
    for word in ("password", "api_key", "secret=", "totp"):
        assert word not in raw  # no credentials in provider config


async def test_health_run_gives_its_connections_back(monkeypatch: pytest.MonkeyPatch) -> None:
    """The worker runs this every 30 minutes; a pool left open each time exhausts PostgreSQL."""
    from types import SimpleNamespace

    from retcom_market.gateway import cli, factory, registry

    closed: list[str] = []

    async def close_redis() -> None:
        closed.append("redis")

    async def broken(gateway: object) -> list[dict[str, object]]:
        raise RuntimeError("provider check crashed")

    built = SimpleNamespace(
        gateway=SimpleNamespace(adapters={}),
        engine=SimpleNamespace(dispose=lambda: closed.append("db")),
        redis=SimpleNamespace(aclose=close_redis),
    )
    monkeypatch.setattr(factory, "build", lambda s: built)
    monkeypatch.setattr(registry, "gather_health", broken)
    with pytest.raises(RuntimeError):
        await cli._health(SimpleNamespace())  # type: ignore[arg-type]
    assert closed == ["redis", "db"]

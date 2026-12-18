"""Build a Gateway from the md settings: specs (+ local overrides), local adapters, MCP adapters
for enabled MCP providers, Redis-backed cache/quota/limits when Redis is configured, and the DB
status sink."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

from retcom_market.gateway.adapters import local
from retcom_market.gateway.adapters.mcp_adapters import build as build_mcp
from retcom_market.gateway.interfaces import Provider
from retcom_market.gateway.registry import Gateway
from retcom_market.gateway.resilience import RedisCache, RedisQuotaStore
from retcom_market.gateway.spec import LOCAL_FILE, ProvidersFile, load_specs
from retcom_market.gateway.store import DbStatusSink
from retcom_market.md.ratelimit import Budget, RedisLimiter
from retcom_market.md.settings import MdSettings


@dataclass
class Built:
    gateway: Gateway
    engine: Engine | None
    redis: Any


def specs_for(s: MdSettings) -> ProvidersFile:
    return load_specs(local=s.data_dir() / LOCAL_FILE)


def local_adapters(
    specs: ProvidersFile, engine: Engine | None, redis: Any, s: MdSettings
) -> dict[str, Provider]:
    out: dict[str, Provider] = {"yahoo": local.YahooQuotes()}
    out["fundamentals_file"] = local.FundamentalsFile(s.data_dir())
    if engine is not None:
        out["hist_db"] = local.HistDb(engine)
        out["news_db"] = local.NewsDb(engine)
        out["chain_snapshots"] = local.ChainSnapshots(engine)
        out["angel_cache"] = local.AngelCache(engine, redis)
    names = {p.name for p in specs.providers}
    return {k: v for k, v in out.items() if k in names}


def build(s: MdSettings, *, persist: bool = True) -> Built:
    specs = specs_for(s)
    engine = (
        create_engine(s.database_url.get_secret_value(), pool_pre_ping=True)
        if s.database_url
        else None
    )
    redis: Any = None
    if s.redis_url:
        import redis.asyncio as aioredis

        redis = aioredis.from_url(
            s.redis_url.get_secret_value(), socket_timeout=2, socket_connect_timeout=2
        )
    adapters = local_adapters(specs, engine, redis, s)
    for sp in specs.providers:
        if sp.kind == "mcp" and sp.enabled:
            a = build_mcp(sp)
            if a is not None:
                adapters[sp.name] = a
    kw: dict[str, Any] = {}
    if redis is not None:
        budgets = {
            f"gw:{sp.name}": Budget(
                sp.rate_limit.per_second, sp.rate_limit.per_minute, sp.rate_limit.per_hour
            )
            for sp in specs.providers
        }
        kw |= {
            "cache": RedisCache(redis),
            "quota_store": RedisQuotaStore(redis),
            "limiter": RedisLimiter(redis, budgets),
        }
    sink = DbStatusSink(engine) if engine is not None and persist else None
    gw = Gateway(specs, adapters, sink=sink, **kw)
    if sink is not None:
        sink.restore(gw)
    return Built(gw, engine, redis)

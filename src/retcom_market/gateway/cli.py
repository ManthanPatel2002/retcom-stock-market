"""``bin/md providers ...`` and ``bin/md coverage ...`` (wired from ``md/__main__.py``).

- ``providers list``: the registry (config + current status), no network.
- ``providers health``: one health call per enabled provider.
- ``providers tools <name>``: MCP discovery only (tool names, deny check, schema hash). Works on a
  disabled provider so it can be reviewed before enabling; no tool is called.
- ``providers smoke <name> --live --symbol X``: discovery plus at most ``--max-calls`` real tool
  calls (one per mapped category). Without ``--live`` it stops after discovery.
- ``coverage refresh|report``: recompute / print ``md.data_coverage``.

Output is JSON on stdout. Errors print a code, never a stack trace or a payload.
"""

from __future__ import annotations

import argparse
import asyncio
import json
from datetime import UTC, date, datetime, timedelta
from typing import Any

from retcom_market.gateway.adapters.mcp_adapters import McpAdapter
from retcom_market.gateway.adapters.mcp_adapters import build as build_mcp
from retcom_market.gateway.interfaces import ProviderError
from retcom_market.gateway.mcp_client import McpConnection, denied
from retcom_market.gateway.models import InstrumentRef
from retcom_market.md.settings import MdSettings

MAX_SMOKE_CALLS = 20


def _print(obj: Any) -> None:
    print(json.dumps(obj, indent=1, default=str))


def add_parsers(sub: Any) -> None:
    pr = sub.add_parser("providers", help="data gateway providers: list / health / tools / smoke")
    pa = pr.add_subparsers(dest="action", required=True)
    pa.add_parser("list")
    pa.add_parser("health")
    pa.add_parser("tools").add_argument("name")
    sm = pa.add_parser("smoke")
    sm.add_argument("name")
    sm.add_argument("--live", action="store_true", help="make real tool calls (default: none)")
    sm.add_argument("--symbol", default="INFY")
    sm.add_argument("--max-calls", type=int, default=5)
    cv = sub.add_parser("coverage", help="data coverage: refresh / report")
    cv.add_argument("action", choices=("refresh", "report"))


async def _tools(s: MdSettings, name: str) -> dict[str, Any]:
    from retcom_market.gateway.factory import specs_for

    sp = next((p for p in specs_for(s).providers if p.name == name), None)
    if sp is None or sp.mcp is None:
        raise ProviderError(name, "not_mcp", "unknown or not an MCP provider")
    if sp.verification == "excluded":
        raise ProviderError(name, "excluded", "provider is excluded")
    async with McpConnection(sp) as c:
        d = await c.discover()
        return {
            "provider": name,
            "tools": [
                {
                    "name": t.name,
                    "denied": denied(t.name),
                    "allowed": t.name in sp.mcp.allowed_tools,
                }
                for t in d.tools
            ],
            "schema_sha256": d.sha256,
            "pinned": sp.mcp.schema_sha256,
            "drift": d.drift,
            "callable": c.callable_tools(),
        }


async def _smoke(s: MdSettings, a: argparse.Namespace) -> dict[str, Any]:
    from retcom_market.gateway.factory import specs_for

    out: dict[str, Any] = {"discovery": await _tools(s, a.name)}
    if not a.live:
        out["calls"] = "skipped (pass --live to make real tool calls)"
        return out
    sp = next(p for p in specs_for(s).providers if p.name == a.name)
    adapter = build_mcp(sp)
    if not isinstance(adapter, McpAdapter):
        raise ProviderError(a.name, "no_adapter")
    budget = max(1, min(a.max_calls, MAX_SMOKE_CALLS))
    ref = InstrumentRef(exchange="NSE", symbol=a.symbol.upper())
    now = datetime.now(UTC)
    plan: list[tuple[str, Any]] = [
        ("quote", lambda: adapter.quote(ref)),  # type: ignore[attr-defined]
        ("bars_1d", lambda: adapter.bars(ref, "1d", now.date() - timedelta(days=30), now.date())),  # type: ignore[attr-defined]
        ("fundamentals", lambda: adapter.fundamentals(ref.symbol)),  # type: ignore[attr-defined]
        ("filings", lambda: adapter.filings(ref.symbol, now - timedelta(days=30), 5)),  # type: ignore[attr-defined]
    ]
    calls: list[dict[str, Any]] = []
    try:
        for cat, fn in plan:
            if cat not in sp.categories or len(calls) >= budget:
                continue
            try:
                v = await fn()
                items = v if isinstance(v, list) else [v]
                calls.append(
                    {
                        "category": cat,
                        "ok": True,
                        "records": len(items),
                        "sample": items[0].model_dump(mode="json") if items else None,
                    }
                )
            except ProviderError as e:
                calls.append({"category": cat, "ok": False, "code": e.code})
    finally:
        await adapter.aclose()
    out["calls"] = calls
    return out


async def _health(s: MdSettings) -> list[dict[str, Any]]:
    from retcom_market.gateway.factory import build
    from retcom_market.gateway.registry import gather_health

    b = build(s)
    try:
        return await gather_health(b.gateway)
    finally:
        for ad in b.gateway.adapters.values():
            if isinstance(ad, McpAdapter):
                await ad.aclose()
        # The worker calls this every 30 minutes in one process: give the connections back.
        if b.redis is not None:
            await b.redis.aclose()
        if b.engine is not None:
            b.engine.dispose()


def run(s: MdSettings, a: argparse.Namespace) -> int:
    try:
        if a.cmd == "providers":
            if a.action == "list":
                from retcom_market.gateway.factory import build

                _print(asyncio.run(build(s, persist=False).gateway.snapshot()))
            elif a.action == "health":
                _print(asyncio.run(_health(s)))
            elif a.action == "tools":
                _print(asyncio.run(_tools(s, a.name)))
            else:
                _print(asyncio.run(_smoke(s, a)))
            return 0
        from retcom_market.gateway import coverage
        from retcom_market.gateway.factory import build as _b

        eng = _b(s, persist=False).engine
        if eng is None:
            print("error: DATABASE_URL is not set")
            return 2
        if a.action == "refresh":
            _print({"written": coverage.refresh(eng, s.data_dir()), "at": date.today()})
        else:
            _print(coverage.report(eng))
        return 0
    except ProviderError as e:
        print(f"error: {e.provider}: {e.code}")
        return 1

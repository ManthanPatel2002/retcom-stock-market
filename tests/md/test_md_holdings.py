"""Read-only holdings: parser, poller, and the guard that the client has no write routes."""

from __future__ import annotations

import ast
import asyncio
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from retcom_market.md import holdings as H
from retcom_market.md import smartapi

NOW = datetime(2026, 12, 4, 10, 0, tzinfo=UTC)


def test_summarize_totals_and_skips_bad_rows() -> None:
    rows: list[dict[str, Any]] = [
        {
            "tradingsymbol": "INFY-EQ",
            "exchange": "NSE",
            "quantity": 10,
            "averageprice": "1500",
            "ltp": "1600.5",
            "close": "1590",
        },
        {
            "tradingsymbol": "TCS-EQ",
            "exchange": "NSE",
            "quantity": "2",
            "averageprice": 4000,
            "ltp": 3900,
            "close": None,
        },
        {"tradingsymbol": "X", "quantity": 1, "averageprice": "abc", "ltp": 1},
        {"tradingsymbol": "Y", "quantity": -1, "averageprice": 1, "ltp": 1},
        {"tradingsymbol": "Z", "quantity": 1.5, "averageprice": 1, "ltp": 1},
        {"quantity": 1, "averageprice": 1, "ltp": 1},
        {"tradingsymbol": "N", "quantity": 1, "averageprice": "NaN", "ltp": 1},
    ]
    d = H.summarize(rows, NOW)
    assert d["count"] == 2 and d["skipped"] == 5
    assert d["invested"] == "23000.00" and d["value"] == "23805.00"
    assert d["pnl"] == "805.00" and d["pnl_pct"] == "3.50" and d["day_change"] == "105.00"
    assert d["items"][0]["symbol"] == "INFY-EQ" and d["items"][1]["day_change"] is None
    assert d["currency"] == "INR"


def test_summarize_empty() -> None:
    d = H.summarize([], NOW)
    assert d["count"] == 0 and d["pnl_pct"] is None and d["pnl"] == "0.00"


class FakeClient:
    async def holdings(self) -> list[dict[str, Any]]:
        return [{"tradingsymbol": "A", "quantity": 1, "averageprice": 1, "ltp": 2}]


class FakeRedis:
    def __init__(self) -> None:
        self.data: dict[str, tuple[str, int | None]] = {}

    async def set(self, name: str, value: str, ex: int | None = None) -> None:
        self.data[name] = (value, ex)


def test_poll_once_writes_redis() -> None:
    r = FakeRedis()
    asyncio.run(H.poll_once(FakeClient(), r, NOW))
    raw, ex = r.data[H.KEY]
    assert ex == H.TTL_S and json.loads(raw)["pnl"] == "1.00"


BANNED = ("/ord" + "er", "gt" + "t", "conv" + "ert", "can" + "cel", "mod" + "ify")


def test_client_routes_are_read_only() -> None:
    """Guard: the SmartAPI client defines no write routes (PAPER ONLY)."""
    src = Path(smartapi.__file__).read_text()
    paths = [
        n.value
        for n in ast.walk(ast.parse(src))
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value.startswith("/rest/")
    ]
    assert paths, "expected route constants"
    assert not [p for p in paths if any(b in p.lower() for b in BANNED)]
    assert smartapi.P_HOLDING.endswith("/portfolio/v1/getHolding")

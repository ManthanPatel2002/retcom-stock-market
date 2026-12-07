"""Advisor history from Angel One: token resolution, request windows, batching, failures."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import Engine, create_engine, event, insert

from retcom_market.advisor.data import angel
from retcom_market.md import db as mdb
from retcom_market.md.smartapi import SmartApiError

NOW = datetime(2026, 12, 7, 6, 0, tzinfo=UTC)


@pytest.fixture
def eng() -> Iterator[Engine]:
    e = create_engine("sqlite://")

    @event.listens_for(e, "connect")
    def _attach(conn: Any, _rec: Any) -> None:
        conn.execute("ATTACH DATABASE ':memory:' AS md")

    mdb.Instrument.__table__.create(e)  # type: ignore[attr-defined]
    rows = [
        ("2885", "RELIANCE-EQ"),
        ("2886", "RELIANCE-BE"),
        ("1594", "INFY-EQ"),
        ("9999", "OLDCO-EQ"),
    ]
    with e.begin() as c:
        for tok, sym in rows:
            c.execute(
                insert(mdb.Instrument),
                {
                    "token": tok,
                    "exchange": "NSE",
                    "kind": "EQ",
                    "symbol": sym,
                    "underlying": sym.split("-")[0],
                    "name": sym.split("-")[0],
                    "lot_size": 1,
                    "tick_size": Decimal("0.05"),
                    "multiplier": Decimal(1),
                    "settlement": "none",
                    "active": sym != "OLDCO-EQ",
                    "updated_at": NOW,
                },
            )
    yield e
    e.dispose()


def test_resolve_tokens_prefers_eq_and_skips_inactive(eng: Engine) -> None:
    got = angel.resolve_tokens(eng, ["RELIANCE", "INFY", "OLDCO", "NIFTY", "NOSUCH"])
    assert got == {
        "RELIANCE": ("NSE", "2885"),
        "INFY": ("NSE", "1594"),
        "NIFTY": ("NSE", "99926000"),
    }


def test_windows_split_and_empty() -> None:
    a = datetime(2026, 1, 1, tzinfo=UTC)
    ws = angel.windows(a, a + timedelta(days=65), 30)
    assert [(x - a).days for x, _ in ws] == [0, 30, 60] and ws[-1][1] == a + timedelta(days=65)
    assert angel.windows(a, a, 30) == []


@dataclass
class C:
    ts: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int


def candle(day: int, px: str = "100") -> C:
    p = Decimal(px)
    return C(datetime(2026, 12, day, 18, 30, tzinfo=UTC), p, p + 1, p - 1, p, 10)


class FakeClient:
    def __init__(
        self,
        fail: dict[str, str] | None = None,
        login_fails: bool = False,
        throttle: int = 0,
    ) -> None:
        self.calls: list[tuple[str, str, str]] = []
        self.fail = fail or {}
        self.throttle = throttle
        self.login_fails = login_fails
        self.closed = False

    async def login(self) -> None:
        if self.login_fails:
            raise SmartApiError("auth")

    async def logout(self) -> None:
        return None

    async def close(self) -> None:
        self.closed = True

    async def candles(self, exch: str, tok: str, iv: str, a: datetime, b: datetime) -> list[C]:
        self.calls.append((exch, tok, iv))
        if self.throttle > 0:
            self.throttle -= 1
            raise SmartApiError("rate_limited")
        if tok in self.fail:
            raise SmartApiError(self.fail[tok])
        return [candle(2, "101"), candle(1, "100"), candle(2, "101")]  # unsorted + duplicate


def test_histories_batch_sorts_dedups_and_reports(eng: Engine) -> None:
    fc = FakeClient(fail={"1594": "rate_limited"})
    h = angel.AngelHistory(eng, lambda: fc, now_fn=lambda: NOW, second_pass_wait=0).histories(
        {"RELIANCE": "RELIANCE.NS", "INFY": "INFY.NS", "NOSUCH": "x", "NIFTY": "^NSEI"}, "1y"
    )
    rel = h["RELIANCE"]
    assert [b.close for b in rel.bars] == [Decimal(100), Decimal(101)] and rel.errors == []
    assert rel.ticker == "angel:NSE:2885"
    assert h["INFY"].bars == [] and h["INFY"].errors == ["angel:rate_limited"]
    assert h["NOSUCH"].errors == ["not_in_instrument_master"]
    assert ("NSE", "99926000", "ONE_DAY") in fc.calls and fc.closed


def test_login_failure_reported_never_faked(eng: Engine) -> None:
    fc = FakeClient(login_fails=True)
    h = angel.AngelHistory(eng, lambda: fc, now_fn=lambda: NOW).histories({"RELIANCE": "x"})
    assert h["RELIANCE"].bars == [] and h["RELIANCE"].errors == ["angel_login:auth"]
    assert fc.closed


def test_throttled_symbols_get_one_second_pass(eng: Engine) -> None:
    fc = FakeClient(throttle=1)
    h = angel.AngelHistory(eng, lambda: fc, now_fn=lambda: NOW, second_pass_wait=0).histories(
        {"RELIANCE": "x"}
    )
    assert len(h["RELIANCE"].bars) == 2 and h["RELIANCE"].errors == [] and len(fc.calls) == 2
    fc2 = FakeClient(throttle=5)  # still throttled on the second pass -> reported, not faked
    h2 = angel.AngelHistory(eng, lambda: fc2, now_fn=lambda: NOW, second_pass_wait=0).histories(
        {"RELIANCE": "x"}
    )
    assert h2["RELIANCE"].bars == [] and h2["RELIANCE"].errors == ["angel:rate_limited"]
    assert len(fc2.calls) == 2

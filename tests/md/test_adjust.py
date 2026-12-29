"""Split repair: spot a new price scale, download the history again, keep real moves."""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import polars as pl

from retcom_market.md import adjust, bulk
from retcom_market.md.candles import Candle

D = Decimal
JOB = bulk.Job("ABC", "NSE", "77")
NOW = datetime(2026, 12, 29, 16, 0, tzinfo=UTC)
FIRST = datetime(2026, 11, 1, 18, 30, tzinfo=UTC)  # IST midnight of 2 Nov


def daily(prices: list[str], start: datetime = FIRST) -> list[Candle]:
    return [
        Candle(start + timedelta(days=i), D(p), D(p) + 1, D(p) - 1, D(p), 100)
        for i, p in enumerate(prices)
    ]


def sink(root: Path, interval: str = "ONE_DAY") -> bulk.ParquetSink:
    return bulk.ParquetSink(root, interval, now=lambda: NOW)


def frame(prices: list[str]) -> pl.DataFrame:
    cs = daily(prices)
    return pl.DataFrame(
        {"ts": [c.ts for c in cs], "open": [c.open for c in cs], "high": [c.high for c in cs],
         "low": [c.low for c in cs], "close": [c.close for c in cs],
         "volume": [1] * len(cs)}, schema=bulk.SCHEMA,
    )  # fmt: skip


def test_rescaled_needs_one_common_factor() -> None:
    old = frame(["1000", "1010", "990"])
    assert adjust.rescaled(old, old) is None
    assert adjust.rescaled(old, frame(["800", "808", "792"])) == 0.8  # 1:4 bonus: no big jump
    assert adjust.rescaled(old, frame(["1000", "1010", "900"])) is None  # one corrected bar
    assert adjust.rescaled(old, frame(["800", "1010", "792"])) is None  # not one factor
    assert adjust.rescaled(old, frame(["1001", "1011", "991"])) is None  # tiny revision
    assert adjust.rescaled(frame([])[:0], old) is None


def test_scale_breaks_ignores_large_but_possible_moves() -> None:
    assert adjust.scale_breaks(frame(["1000", "800", "1000"])) == []
    assert adjust.scale_breaks(frame(["1000", "100", "101"])) == [date(2026, 11, 3)]


def test_nightly_download_flags_a_small_bonus(tmp_path: Path) -> None:
    s = sink(tmp_path)
    s("77", "NSE", daily(["1000"] * 20))
    assert not adjust.load_ledger(tmp_path).daily
    s("77", "NSE", daily(["800"] * 5, FIRST + timedelta(days=17)))
    assert "0.8" in adjust.load_ledger(tmp_path).daily["NSE:77"]


def minutes(day: int, px: str) -> list[Candle]:
    t = datetime(2026, 11, day, 9, 55, tzinfo=UTC)
    return [Candle(t, D(px), D(px), D(px), D(px), 10)]


class Broker:
    def __init__(self, day: list[Candle], minute: list[Candle], fail: bool = False) -> None:
        self.data, self.fail = {"ONE_DAY": day, "ONE_MINUTE": minute}, fail
        self.calls: list[str] = []

    async def __call__(
        self, ex: str, tok: str, interval: str, a: datetime, b: datetime
    ) -> list[Candle]:
        from retcom_market.md.smartapi import SmartApiError

        self.calls.append(interval)
        if self.fail:
            raise SmartApiError("rate_limited")
        return [c for c in self.data[interval] if a <= c.ts < b]


def fix(root: Path, br: Broker, **kw: Any) -> adjust.RepairResult:
    return asyncio.run(
        adjust.repair([JOB], br, root, sink(root), sink(root, "ONE_MINUTE"), NOW, **kw)
    )


def test_repair_puts_daily_and_minute_history_on_one_scale(tmp_path: Path) -> None:
    sink(tmp_path)("77", "NSE", daily(["1000"] * 10 + ["100"] * 5))
    sink(tmp_path, "ONE_MINUTE")("77", "NSE", [c for d in range(2, 12) for c in minutes(d, "1000")])
    br = Broker(daily(["100"] * 15), [c for d in range(2, 17) for c in minutes(d, "100")])
    r = fix(tmp_path, br)
    assert (r.daily, r.minute, r.left, r.real_moves) == (["ABC"], ["ABC"], 0, {})
    got = bulk.load(tmp_path, "NSE", "ONE_DAY", "77", date(2026, 1, 1), NOW.date())
    assert set(got["close"].to_list()) == {D("100.000000")}
    n = len(br.calls)
    again = fix(tmp_path, br, scan_minutes=True)
    assert again.daily == [] and len(br.calls) == n  # nothing left to download


def test_a_real_move_is_downloaded_once_only(tmp_path: Path) -> None:
    real = daily(["1000"] * 5 + ["300"] * 5)  # e.g. a demerger: the broker shows it too
    sink(tmp_path)("77", "NSE", real)
    br = Broker(real, [])
    assert fix(tmp_path, br).real_moves == {"ABC": ["2026-11-07"]}
    n = len(br.calls)
    assert fix(tmp_path, br).daily == [] and len(br.calls) == n


def test_failures_and_deadline_keep_the_work_for_tomorrow(tmp_path: Path) -> None:
    sink(tmp_path)("77", "NSE", daily(["1000"] * 5 + ["100"] * 5))
    r = fix(tmp_path, Broker([], [], fail=True))
    assert r.failed == ["ABC"] and r.left == 1
    late = fix(tmp_path, Broker([], []), deadline=0.0)
    assert late.left == 1 and late.failed == []
    assert "NSE:77" in adjust.load_ledger(tmp_path).daily

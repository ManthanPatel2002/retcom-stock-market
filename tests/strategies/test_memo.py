"""Remembered indicators: the same trades as a fresh calculation, and never across days."""

from __future__ import annotations

import random
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

import pytest

from retcom_market.advisor.indicators import Bar
from retcom_market.advisor.rules import default_rules
from retcom_market.strategies import engine
from retcom_market.strategies import factors as fx
from retcom_market.strategies.base import defaults
from retcom_market.strategies.evaluate import grid
from retcom_market.strategies.templates import REGISTRY

D = Decimal
END = date(2024, 6, 28)
DAYS = [d for i in range(900) if (d := END - timedelta(days=899 - i)).weekday() < 5]


def walk(k: int) -> list[Bar]:
    """A seeded random walk upwards, with volume jumps on strong days."""
    rng, x, out = random.Random(k), 200.0, []  # noqa: S311 - test prices, not security
    for d in DAYS:
        move = rng.gauss(0.0015, 0.015)
        x *= 1 + move
        c = D(str(round(x, 2)))
        out.append(Bar(datetime.combine(d, time(4), UTC), c, c * D("1.008"), c * D("0.992"), c,
                       4_000_000 if move > 0.02 else 2_000_000))  # fmt: skip
    return out


def data() -> engine.Dataset:
    return engine.Dataset(daily={f"S{k}": walk(k) for k in range(12)}, index={"NIFTY": walk(1)})


@pytest.mark.parametrize("sid", ["tech_pullback", "tech_52wk_breakout", "tech_trend_hold"])
def test_a_shared_dataset_gives_the_same_trades_as_a_fresh_one(sid: str) -> None:
    s, shared, rules, n = REGISTRY[sid], data(), default_rules(), 0
    for p in (defaults(s), *grid(s)[:3]):
        a = engine.run(s, shared, rules, date(2023, 12, 1), END, p).trades
        b = engine.run(s, data(), rules, date(2023, 12, 1), END, p).trades
        assert [t.as_dict() for t in a] == [t.as_dict() for t in b]
        n += len(a)
    assert n > 0


def test_each_day_has_its_own_values_and_a_plain_list_has_none() -> None:
    d = data()
    one, two = d.upto("S1", DAYS[-2]), d.upto("S1", DAYS[-1])
    assert fx.sma_last(one, 50) != fx.sma_last(two, 50)
    assert d.upto("S1", DAYS[-1]) is two and two.memo
    assert fx.sma_last(list(two), 50) == fx.sma_last(two, 50)


def test_the_number_of_remembered_views_is_bounded(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(engine, "MAX_VIEWS", 10)
    d = data()
    for day in DAYS[-40:]:
        d.upto("S1", day)
    assert len(d._views) <= 10

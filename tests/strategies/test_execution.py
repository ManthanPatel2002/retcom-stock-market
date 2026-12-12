"""Backtest execution settings (Milestone E): the legacy default is unchanged, a volume cap
and rupee sizing are applied and recorded, and the sensitivity run compares caps."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from test_engine import RULES, Toy, data_up

from retcom_market.advisor.paper import LiquidityCap
from retcom_market.strategies import engine, evaluate

D = Decimal
START, END = date(2023, 1, 10), date(2023, 4, 28)


def test_the_default_is_the_legacy_run() -> None:
    a = engine.run(Toy(), data_up(), RULES, START, END)
    b = engine.run(Toy(), data_up(), RULES, START, END, execution=engine.Execution())
    assert a.trades == b.trades and a.liquidity == b.liquidity == {}


def test_rupee_sizing_with_a_tight_cap_shrinks_or_skips_fills() -> None:
    # 100_000 volume per bar; ₹1 crore at ~₹110 is ~90,000 shares: a 1% cap allows 1,000
    ex = engine.Execution(cap=LiquidityCap(D("0.01")), position_value=D(10_000_000))
    r = engine.run(Toy(), data_up(), RULES, START, END, execution=ex)
    assert r.liquidity.get("entry_capped", 0) > 0
    rej = engine.Execution(
        cap=LiquidityCap(D("0.01"), on_short="reject"), position_value=D(10_000_000)
    )
    r2 = engine.run(Toy(), data_up(), RULES, START, END, execution=rej)
    assert r2.trades == [] and r2.liquidity["rejected"] > 0


def test_execution_is_recorded_in_the_manifest() -> None:
    ex = engine.Execution(cap=LiquidityCap(D("0.05")), position_value=D(500_000))
    m = evaluate.lineage("toy", {}, {}, execution=ex, liquidity={"entry_capped": 2})
    e = m["execution"]
    assert e["volume_cap"]["max_participation"] == "0.05" and e["position_value"] == "500000"
    assert e["liquidity_events"] == {"entry_capped": 2}
    legacy = evaluate.lineage("toy", {}, {})["execution"]
    assert legacy["volume_cap"] is None and legacy["fixed_quantity"] == engine.QTY


def test_sensitivity_compares_caps_on_the_same_data() -> None:
    base = engine.Execution(position_value=D(10_000_000))
    rows = evaluate.liquidity_sensitivity(
        Toy(), data_up(), RULES, START, END, None, base, (None, D("0.10"), D("0.01"))
    )
    assert [r["max_participation"] for r in rows] == [None, "0.10", "0.01"]
    assert rows[0]["liquidity_events"] == {} and rows[2]["liquidity_events"]


def test_bad_sizing_is_refused() -> None:
    with pytest.raises(ValueError):
        engine.Execution(position_value=D(0))

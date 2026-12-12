"""Backtest reproducibility manifest (backtest-lineage.v2, Milestone D §13.2).

Runs on a small hand-made Parquet store in a temp folder (test data, not market data), built
through the real loader with a recorded universe, so no database is needed."""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import polars as pl
import pytest

from retcom_market.advisor.costs import Segment
from retcom_market.advisor.rules import Rules, load_rules
from retcom_market.md import bulk
from retcom_market.md.registry import Registry
from retcom_market.sim import rules as sim_rules
from retcom_market.strategies import data as sdata
from retcom_market.strategies import engine, evaluate
from retcom_market.strategies.base import Context, Param, Params, Signal

D = Decimal
IST = ZoneInfo("Asia/Kolkata")
START, END = date(2023, 3, 1), date(2023, 6, 30)
CLEAN = {"commit": "a" * 40, "dirty": False, "changed_files": 0}
ENV = {"python": "3.x", "lockfile": "requirements.lock", "lockfile_sha256": "sha256:" + "b" * 64}
UNIVERSE = [["NIFTY", "NSE", "99926000", True], ["ABC", "NSE", "11", False]]


class Up:
    """Buy-stop above the high after two up closes (test strategy)."""

    id = "repro_toy"
    style = "swing"
    timeframe = "1d"
    params = (Param("hold", D(2), D(6), D(4), D(2)),)
    needs = frozenset[str]()
    decide_at = time(15, 45)

    def signals(self, ctx: Context, p: Params) -> list[Signal]:
        out = []
        for sym, bars in ctx.bars.items():
            if len(bars) >= 3 and bars[-1].close > bars[-2].close > bars[-3].close:
                e = bars[-1].high + 1
                out.append(
                    Signal(
                        sym,
                        "buy",
                        "stop",
                        e,
                        e - 10,
                        ((e + 20, 100),),
                        valid_days=3,
                        holding_days_max=int(p["hold"]),
                        segment=Segment.DELIVERY,
                    )
                )
        return out


def _write(root: Path, token: str, closes: Sequence[Decimal]) -> None:
    rows, d = [], date(2021, 1, 1)
    for c in closes:
        while d.weekday() >= 5:
            d += timedelta(days=1)
        rows.append((datetime.combine(d, time(0), IST).astimezone(UTC), c))
        d += timedelta(days=1)
    df = pl.DataFrame(
        {
            "ts": [r[0] for r in rows],
            "open": [r[1] for r in rows],
            "high": [r[1] + 2 for r in rows],
            "low": [r[1] - 2 for r in rows],
            "close": [r[1] for r in rows],
            "volume": [100_000] * len(rows),
        },
        schema=bulk.SCHEMA,
    )
    for y in sorted(set(df["ts"].dt.year().to_list())):
        p = bulk.path_for(root / "hist", "NSE", "ONE_DAY", token, y)
        p.parent.mkdir(parents=True, exist_ok=True)
        df.filter(pl.col("ts").dt.year() == y).write_parquet(p)


def store(tmp: Path, bump: Decimal = Decimal(0)) -> Path:
    n = 700
    _write(tmp, "99926000", [D(18000) + i for i in range(n)])
    stock = [D(100) + (i % 9) * 3 + i for i in range(n)]
    stock[600] += bump  # one bar inside the test window (April 2023)
    _write(tmp, "11", stock)
    (tmp / "universe.json").write_text(json.dumps(UNIVERSE))
    return tmp


def run(
    root: Path,
    params: dict[str, Decimal] | None = None,
    rules: Rules | None = None,
    **lin: Any,
) -> tuple[dict[str, Any], list[engine.TradeRecord]]:
    data = sdata.build(
        None,
        root,
        START,
        END,
        fundamentals_mode="ignore",
        jobs=sdata.universe_file(root / "universe.json"),
    )
    strat = Up()
    r = engine.run(strat, data, rules or load_rules(), START, END, params)
    cov = sdata.coverage(data)
    kw = {"code": CLEAN, "env": ENV, **lin}
    man = evaluate.lineage(
        strat.id,
        {k: str(v) for k, v in r.params.items()},
        cov,
        technical_only=True,
        data=data,
        strategy=strat,
        window={"start": START, "end": END, "warm_up_start": sdata.warm_start(START)},
        trades=r.trades,
        **kw,
    )
    return man, r.trades


@pytest.fixture
def root(tmp_path: Path) -> Path:
    return store(tmp_path)


def test_same_backtest_twice_gives_the_same_manifest_and_trades(root: Path) -> None:
    a, ta = run(root)
    b, tb = run(root)
    assert ta and [t.as_dict() for t in ta] == [t.as_dict() for t in tb]  # exact, no tolerance
    assert a == b
    assert a["lineage_version"] == "backtest-lineage.v2" and a["bars"]["files_hashed"] is True
    assert a["outputs"]["sha256"] == b["outputs"]["sha256"]


def test_inputs_and_configuration_are_identified_by_hashes(root: Path) -> None:
    m, _ = run(root)
    assert m["params_sha256"].startswith("sha256:") and len(m["params_sha256"]) == 71
    assert m["bars"]["daily"]["series"] == 1 and m["bars"]["index"]["series"] == 1
    assert m["universe"]["source"] == "file" and m["universe"]["members"] == [
        ["ABC", "NSE", "11", False],
        ["NIFTY", "NSE", "99926000", True],
    ]
    assert m["universe"]["survivorship_biased"] is True
    assert m["strategy_code_sha256"].startswith("sha256:")
    assert m["window"] == {
        "end": "2023-06-30",
        "start": "2023-03-01",
        "warm_up_start": "2021-03-01",
    }


def test_changed_data_changes_the_dataset_hash_only_for_that_series(tmp_path: Path) -> None:
    a, _ = run(store(tmp_path / "a"))
    b, _ = run(store(tmp_path / "b", bump=D("0.05")))
    assert a["bars"]["daily"]["sha256"] != b["bars"]["daily"]["sha256"]
    assert a["bars"]["index"]["sha256"] == b["bars"]["index"]["sha256"]


def test_changed_parameters_change_the_strategy_hash(root: Path) -> None:
    a, _ = run(root, {"hold": D(4)})
    b, _ = run(root, {"hold": D(6)})
    assert a["params_sha256"] != b["params_sha256"] and a["params_hash"] != b["params_hash"]
    assert a["bars"] == b["bars"]


def test_changed_costs_change_results_and_the_rules_version(root: Path, tmp_path: Path) -> None:
    base = load_rules()
    text = (Path(sim_rules.__file__).parent / "defaults" / "paper_rules.toml").read_text()
    assert text.count('stamp_buy = "0.00015"') == 1  # delivery stamp duty row
    f = tmp_path / "dearer_rules.toml"
    f.write_text(text.replace('stamp_buy = "0.00015"', 'stamp_buy = "0.0015"'))
    dear = base.model_copy()
    dear._sim = sim_rules.load_rules(str(f))
    cheap, cheap_t = run(root, sim_rules=base.sim)
    dearer, dear_t = run(root, rules=dear, sim_rules=dear.sim)
    assert len(cheap_t) == len(dear_t) > 0
    assert [t.entry_at for t in dear_t] == [t.entry_at for t in cheap_t]  # same fills
    assert sum(t.net for t in dear_t) < sum(t.net for t in cheap_t)  # costs feed the P&L
    assert cheap["simulator"]["rules_version"] != dearer["simulator"]["rules_version"]
    assert cheap["outputs"]["sha256"] != dearer["outputs"]["sha256"]


def test_a_different_code_revision_is_represented(root: Path) -> None:
    a, _ = run(root)
    b, _ = run(root, code={**CLEAN, "commit": "c" * 40})
    assert a["code"]["commit"] != b["code"]["commit"] and a != b
    dirty, _ = run(root, code={**CLEAN, "dirty": True, "changed_files": 2})
    assert dirty["reproducibility"]["complete"] is False
    assert "uncommitted code changes" in dirty["reproducibility"]["missing"]


def test_complete_only_when_every_input_is_pinned(root: Path) -> None:
    snap = Registry(root / "hist").snapshot(now=datetime(2026, 12, 12, tzinfo=UTC))
    pinned = {"id": snap["id"], "files": snap["summary"]["files"]}
    no_snap, _ = run(root)
    assert (
        "bars not pinned to a dataset snapshot (backtest --snapshot)"
        in (no_snap["reproducibility"]["missing"])
    )
    full, _ = run(root, snapshot=pinned)
    assert full["bars"]["snapshot"] == pinned
    assert full["reproducibility"] == {
        "complete": True,
        "missing": [],
        "caveats": full["reproducibility"]["caveats"],
    }
    assert any("survivorship" in c for c in full["reproducibility"]["caveats"])
    assert any("exchange charge" in c for c in full["reproducibility"]["caveats"])
    no_lock, _ = run(root, env={**ENV, "lockfile_sha256": None}, snapshot=pinned)
    unknown, _ = run(
        root, code={"commit": None, "dirty": None, "changed_files": None}, snapshot=pinned
    )
    for m, why in ((no_lock, "no dependency lockfile"), (unknown, "code revision unknown")):
        assert m["reproducibility"]["complete"] is False and why in m["reproducibility"]["missing"]


def test_unavailable_inputs_are_disclosed_never_claimed(root: Path) -> None:
    bare = evaluate.lineage(
        "x", {}, {"fundamentals_dataset": {"present": False}}, code=CLEAN, env=ENV
    )
    rep = bare["reproducibility"]
    assert rep["complete"] is False
    assert "bars and universe not hashed (no dataset given)" in rep["missing"]
    assert "fundamentals file absent" in rep["missing"] and "outputs not hashed" in rep["missing"]
    assert bare["bars"]["files_hashed"] is False and bare["universe"] is None
    assert bare["fundamentals"]["point_in_time_verified"] is False


def test_skipped_invalid_bars_are_counted_in_the_manifest(root: Path) -> None:
    p = bulk.path_for(root / "hist", "NSE", "ONE_DAY", "11", 2023)
    df = pl.read_parquet(p)
    bad = df.with_columns(
        pl.when(pl.int_range(pl.len()) == 5)
        .then(pl.col("low") - 1)  # high below low: invalid
        .otherwise(pl.col("high"))
        .alias("high")
    )
    bad.write_parquet(p)
    m, _ = run(root)
    assert m["bars"]["load_issues"] == {"ABC": {"skipped_invalid": 1, "volume_missing": 0}}


def test_universe_file_rejects_bad_members(tmp_path: Path) -> None:
    p = tmp_path / "u.json"
    p.write_text(json.dumps({"lineage": {"universe": {"members": [["X", "NSE"]]}}}))
    with pytest.raises(ValueError):
        sdata.universe_file(p)
    p.write_text("[]")
    with pytest.raises(ValueError):
        sdata.universe_file(p)
    with pytest.raises(ValueError):
        sdata.build(None, tmp_path, START, END)


def test_minute_store_records_files_read_and_counts_bad_bars_once(tmp_path: Path) -> None:
    t0 = datetime(2024, 1, 2, 3, 45, tzinfo=UTC)
    ts = [t0 + timedelta(minutes=i) for i in range(5)]
    df = pl.DataFrame(
        {
            "ts": ts,
            "open": [D(10)] * 5,
            "high": [D(11), D(11), D(8), D(11), D(11)],  # bar 2: high below low
            "low": [D(9)] * 5,
            "close": [D(10)] * 5,
            "volume": [5] * 5,
        },
        schema=bulk.SCHEMA,
    )
    p = bulk.path_for(tmp_path, "NSE", "ONE_MINUTE", "11", 2024)
    p.parent.mkdir(parents=True)
    df.write_parquet(p)
    ms = sdata.MinuteStore(tmp_path, {"ABC": ("NSE", "11")})
    for _ in range(3):  # the engine reads a day many times
        assert len(ms("ABC", date(2024, 1, 2))) == 4
    assert ms.issues == {"ABC": {"skipped_invalid": 1, "volume_missing": 0}}
    assert list(ms.files_read) == ["NSE/ONE_MINUTE/11/2024.parquet"]
    assert ms.files_read["NSE/ONE_MINUTE/11/2024.parquet"].startswith("sha256:")

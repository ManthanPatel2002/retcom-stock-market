"""Synthetic end-to-end lifecycle (Milestone E, Phase R), all local and offline:

dataset snapshot -> validated derivative -> point-in-time universe -> point-in-time
fundamentals -> backtest pinned to the snapshot -> replay after the store changed ->
recommendation through the one write path (throwaway SQLite) -> paper simulation from bars ->
paper-event.v1 from the paper engine. A guard fails the test if anything opens a network
connection or builds a broker client (no broker, no live database, no paid API)."""

from __future__ import annotations

import json
import socket
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal as D
from pathlib import Path
from typing import Any

import pytest
from test_reproducibility import CLEAN, END, ENV, START, Up, store

from retcom_market.advisor import db as adb
from retcom_market.advisor import store as rec_store
from retcom_market.advisor.indicators import Bar
from retcom_market.advisor.models import RecommendationIn
from retcom_market.advisor.paper import LiquidityCap
from retcom_market.advisor.risk import load_risk_config
from retcom_market.advisor.rules import default_rules, load_rules
from retcom_market.md import bulk
from retcom_market.md.registry import Registry, drop_bad_bars
from retcom_market.sim import events as paper_events
from retcom_market.sim.engine import Engine, OrderRequest
from retcom_market.sim.rules import IST
from retcom_market.sim.rules import load_rules as load_sim_rules
from retcom_market.sim.types import Exchange, Instrument, Kind, Level, Product, Quote, Side
from retcom_market.strategies import data as sdata
from retcom_market.strategies import engine, evaluate
from retcom_market.strategies import universe as U

NOW = datetime(2026, 12, 7, 14, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def no_network_no_broker(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_a: Any, **_k: Any) -> None:
        raise AssertionError("the lifecycle test tried to open a network connection")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    from retcom_market.md import smartapi

    monkeypatch.setattr(smartapi.SmartApiClient, "__init__", refuse)


def backtest(root: Path, data_dir: Path, history: U.UniverseHistory, snap: dict[str, Any]):
    data = sdata.build(
        None,
        data_dir,
        START,
        END,
        fundamentals_mode="ignore",
        jobs=sdata.universe_file(data_dir / "universe.json"),
        history=history,
        bars_root=root,
    )
    strat = Up()
    ex = engine.Execution(cap=LiquidityCap(D("0.05")), position_value=D(100_000))
    r = engine.run(strat, data, load_rules(), START, END, execution=ex)
    man = evaluate.lineage(
        strat.id,
        {k: str(v) for k, v in r.params.items()},
        sdata.coverage(data),
        technical_only=True,
        data=data,
        strategy=strat,
        window={"start": START, "end": END, "warm_up_start": sdata.warm_start(START)},
        trades=r.trades,
        code=CLEAN,
        env=ENV,
        snapshot=snap,
        execution=ex,
        liquidity=r.liquidity,
    )
    return man, r.trades, data


def test_lifecycle_end_to_end(tmp_path: Path) -> None:
    d = store(tmp_path)
    reg = Registry(d / "hist")

    # 1. snapshot the bars, then a validated derivative that names its parent
    man = reg.snapshot(now=NOW, note="e2e")
    pinned = {"id": man["id"], "files": man["summary"]["files"]}
    der = reg.derive(man["id"], "validated-bars", "1", drop_bad_bars, now=NOW)
    assert der["parents"] == [man["id"]]
    assert all(n["dropped_bad"] == 0 for n in der["notes"].values())

    # 2. point-in-time universe covering the whole window
    csv = "name,exchange,token,is_index,valid_from,valid_to,source_ref\n"
    csv += "ABC,NSE,11,false,2021-01-01,,synthetic list\n"
    hist = U.import_csv(
        csv, name="e2e", covers_from=date(2021, 1, 1), covers_to=date(2023, 12, 31), source="t"
    )

    # 3. point-in-time fundamentals: a row is invisible before its filing date
    (d / sdata.FUND_FILE).write_text(
        json.dumps(
            {
                "schema_version": sdata.FUND_SCHEMA,
                "source": "synthetic",
                "rows": {
                    "ABC": [
                        {
                            "symbol": "ABC",
                            "period_end": "2023-03-31",
                            "filed_on": "2023-05-10",
                            "revenue_cr": "100",
                            "pat_cr": "10",
                        }
                    ]
                },
                "failed": {},
            }
        )
    )
    fdata = sdata.build(None, d, START, END, jobs=sdata.universe_file(d / "universe.json"))
    assert fdata.fundamentals_on(date(2023, 5, 9)) == {}
    assert "ABC" in fdata.fundamentals_on(date(2023, 5, 10))

    # 4. backtest from the snapshot: complete manifest, no survivorship, volume cap recorded
    with reg.view(man["id"]) as view:
        first, trades, _ = backtest(view, d, hist, pinned)
    rep = first["reproducibility"]
    assert rep["complete"] is True, rep["missing"]
    assert first["universe"]["survivorship_biased"] is False
    assert first["execution"]["volume_cap"]["max_participation"] == "0.05"
    assert trades

    # 5. the store is revised (a later download); the snapshot still replays the first run
    p = bulk.path_for(d / "hist", "NSE", "ONE_DAY", "11", 2023)
    sink = bulk.ParquetSink(d / "hist", "ONE_DAY", registry=reg, now=lambda: NOW)
    old = bulk.load(d / "hist", "NSE", "ONE_DAY", "11", date(2023, 4, 3), date(2023, 4, 3))
    ts = old["ts"][0]
    from retcom_market.md.smartapi import Candle

    sink("11", "NSE", [Candle(ts, D(900), D(950), D(850), D(900), 1)])
    assert reg.changes()[-1]["kind"] == "revision" and p.exists()
    live_run, _, _ = backtest(d / "hist", d, hist, pinned)
    assert live_run["bars"]["daily"] != first["bars"]["daily"]  # the live store changed
    with reg.view(man["id"]) as view:
        replay, replay_trades, _ = backtest(view, d, hist, pinned)
    assert replay_trades == trades and replay["outputs"] == first["outputs"]
    assert replay["bars"]["daily"] == first["bars"]["daily"]

    # 6. a recommendation through the one write path, then paper-simulated from bars
    with rec_store.session_scope(f"sqlite:///{tmp_path / 'advisor.db'}") as s:
        rid = rec_store.new_run(s, "eod", NOW)
        rec_store.save_snapshot(
            s,
            kind="regime",
            source="t",
            as_of=NOW,
            run_id=rid,
            payload={
                "trend": "up",
                "vol": "normal",
                "vix": "13",
                "allowed_styles": {"long_breakout": "full"},
            },
        )
        rec_store.save_snapshot(
            s,
            kind="news_check",
            source="t",
            as_of=NOW,
            run_id=rid,
            payload={"event_mode": "normal"},
        )
        sid = rec_store.save_snapshot(
            s, kind="universe_bars", source="t", as_of=NOW, run_id=rid, payload={"x": 1}
        )
        rec = RecommendationIn.model_validate(
            {
                "run_id": rid,
                "candidate": {
                    "strategy_id": "swing_s2_breakout",
                    "timeframe": "swing",
                    "instrument": {
                        "exchange": "NSE",
                        "symbol": "ABC",
                        "segment": "delivery",
                        "sector": "it",
                    },
                    "side": "buy",
                    "entry_type": "stop",
                    "entry": "480",
                    "stop_loss": "461.10",
                    "targets": [{"price": "518", "pct_qty": 50}, {"price": "537", "pct_qty": 50}],
                    "valid_until": (NOW + timedelta(days=3)).isoformat(),
                    "atr": "12",
                    "holding_days_max": 20,
                    "snapshot_ids": [sid],
                    "as_of": NOW.isoformat(),
                    "impact_cost_pct": "0.01",
                },
                "reasons": {"technical": ["52-week-high breakout on 2x volume"]},
                "knowledge_used": [
                    "knowledge/20-recommendation-playbooks/swing-positional-playbook.md#3"
                ],
                "invalidation": {"text": "Daily close back below 461", "rule": "CLOSE_BELOW(461)"},
                "votes": [{"agent": "technical-analyst", "bias": "bull", "strength": "0.9"}],
                "regime": {"trend": "up"},
                "news_check": "no high-impact events in window",
            }
        )
        out = rec_store.submit(s, rec, load_risk_config(), default_rules(), NOW)
        assert out["accepted"] and out["book"] != "leader"  # never published automatically
        day = [NOW + timedelta(days=i) for i in (1, 2, 3)]
        bars = [
            Bar(day[0], D(478), D(485), D(476), D(483), 500_000),
            Bar(day[1], D(483), D(520), D(482), D(515), 500_000),
            Bar(day[2], D(515), D(540), D(514), D(538), 500_000),
        ]
        rec_store.update_paper(s, lambda _r: bars, default_rules(), NOW + timedelta(days=4))
        pt = s.get(adb.PaperTrade, out["id"])
        assert pt is not None and pt.entry_price is not None and pt.exit_reason == "target"
        assert pt.net_pnl is not None and pt.net_pnl > 0

    # 7. the paper engine's events meet paper-event.v1 (simulation only)
    eng = Engine(load_sim_rules())
    eng.add_instrument(Instrument("2885", Exchange.NSE, Kind.EQ, "RELIANCE-EQ", "RELIANCE"))
    t0 = datetime(2026, 12, 8, 10, 0, tzinfo=IST)
    eng.open_account("A", D("500000"), t0)
    eng.on_quote(
        Quote("2885", t0, D(1000), (Level(D("999.95"), 1000),), (Level(D("1000.05"), 1000),)), t0
    )
    eng.place(OrderRequest("A", "2885", Side.BUY, 10, product=Product.CNC), t0)
    wire = [json.loads(paper_events.to_wire(e)) for e in eng.drain_events()]
    assert {w["kind"] for w in wire} >= {"fill"}
    assert all(w["schema_version"] == "paper-event.v1" for w in wire)


def test_the_guard_really_blocks_network_and_broker_clients() -> None:
    with pytest.raises(AssertionError, match="network"):
        socket.create_connection(("127.0.0.1", 9))
    with pytest.raises(AssertionError, match="network"):
        socket.socket().connect(("127.0.0.1", 9))
    from retcom_market.md import smartapi

    with pytest.raises(AssertionError):
        smartapi.SmartApiClient()  # type: ignore[call-arg]

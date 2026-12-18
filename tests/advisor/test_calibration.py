"""Confidence calibration from closed paper trades: Wilson interval, the 30-trade floor,
scopes, and that only closed (entered + exited) paper trades count."""

from __future__ import annotations

import os
import secrets
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal as D

import pytest
from sqlalchemy import Engine, create_engine, make_url, select, text
from sqlalchemy.orm import Session

from retcom_market.advisor import calibration as cal
from retcom_market.advisor import db as adb

NOW = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)


def test_wilson_matches_reference_values() -> None:
    lo, hi = cal.wilson(18, 30)  # type: ignore[misc]
    assert (round(lo, 4), round(hi, 4)) == (0.4232, 0.7541)
    assert cal.wilson(0, 0) is None
    lo0, hi0 = cal.wilson(0, 40)  # type: ignore[misc]
    assert lo0 == 0.0 and 0 < hi0 < 0.1


def trades(band: str, n: int, wins: int, agent: str = "technical-trader") -> list[cal.Trade]:
    return [
        cal.Trade(agent, "tech_pullback", band, D(60), D(100) if i < wins else D(-80), NOW)
        for i in range(n)
    ]


def test_bands_below_the_floor_show_no_rate() -> None:
    rows = {r["band"]: r for r in cal.band_rows(trades("high", 30, 18) + trades("low", 29, 20))}
    assert rows["high"]["status"] == "calibrated" and rows["high"]["win_rate"] == "0.6000"
    assert rows["high"]["ci_low"] == "0.4232"
    assert rows["low"] == {"band": "low", "n": 29, "wins": 20, "status": "uncalibrated",
                           "win_rate": None, "ci_low": None, "ci_high": None,
                           "mean_score": "60.0000"}  # fmt: skip
    assert rows["medium"]["n"] == 0 and rows["medium"]["mean_score"] is None


def test_summary_diagnostics_only_with_enough_trades() -> None:
    few = cal.summarize("all", trades("high", 10, 5), None, NOW)
    assert few.status == "uncalibrated" and "score_as_probability" not in few.diagnostics
    assert few.note == "uncalibrated: 10 closed paper trades, need 30"
    many = cal.summarize("all", trades("high", 40, 10), None, NOW)
    assert many.status == "calibrated" and many.diagnostics["overall"]["win_rate"] == "0.2500"
    assert many.diagnostics["score_as_probability"]["brier"] is not None


@pytest.fixture(scope="module")
def engine() -> Iterator[Engine]:
    base = os.environ.get("TEST_DATABASE_URL")
    if not base:
        pytest.skip("TEST_DATABASE_URL not set")
    name = f"retcom_cal_{secrets.token_hex(5)}"  # generated hex: safe to quote into DDL
    admin = create_engine(base, isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(text(f'CREATE DATABASE "{name}"'))
    eng = create_engine(make_url(base).set(database=name))
    with eng.begin() as c:
        c.execute(text("CREATE SCHEMA advisor"))
    adb.metadata.create_all(eng)
    yield eng
    eng.dispose()
    with admin.connect() as c:
        c.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
    admin.dispose()


def rec(
    i: int, status: str, band: str, agent: str, pnl: D | None, exit_at: datetime | None
) -> list[object]:
    r = adb.Recommendation(
        id=f"rec-{i}", run_id="r1", strategy_id="tech_pullback", strategy_version=1,
        timeframe="swing", symbol=f"S{i}", exchange="NSE", segment="delivery", side="buy",
        entry_type="stop", entry=D(100), stop_loss=D(95), targets=[], quantity=1, lots=0,
        lot_size=1, reward_risk=D(2), costs_est_inr=D(1), risk_inr=D(5), risk_pct=D("0.1"),
        confidence_score=D(70), confidence_band=band, valid_until=NOW, status=status,
        record={}, phase="new", created_at=NOW - timedelta(days=40), published=True, agent=agent,
    )  # fmt: skip
    t = adb.PaperTrade(rec_id=r.id, entry_at=NOW - timedelta(days=30), entry_price=D(100),
                       qty_open=0, qty_closed=1, net_pnl=pnl, exit_at=exit_at)  # fmt: skip
    return [r, t]


def test_run_uses_closed_paper_trades_only(engine: Engine) -> None:
    rows: list[object] = []
    i = 0
    for k in range(32):  # 32 closed high-band trades, 20 winners
        i += 1
        rows += rec(i, "closed" if k % 2 else "stopped", "high", "technical-trader",
                    D(50) if k < 20 else D(-40), NOW - timedelta(days=5))  # fmt: skip
    for status, pnl, at in (
        ("open", None, None),  # still open
        ("expired", None, None),  # never entered
        ("closed", D(10), NOW - timedelta(days=400)),  # outside the 365-day window
        ("closed", D(10), NOW + timedelta(days=1)),  # after "now": never read
    ):
        i += 1
        rows += rec(i, status, "medium", "news-trader", pnl, at)
    with Session(engine) as s, s.begin():
        s.add_all(rows[0::2])
        s.flush()
        s.add_all(rows[1::2])
    out = cal.run(engine, NOW)
    assert out == {"scopes": 3, "closed_trades": 32, "status": "calibrated"}
    with Session(engine) as s:
        allr = cal.latest(s)
        assert allr is not None and (allr.n, allr.wins, allr.status) == (32, 20, "calibrated")
        high = next(b for b in allr.bands if b["band"] == "high")
        assert high["win_rate"] == "0.6250"
        scopes = set(s.scalars(select(adb.CalibrationReport.scope)))
        assert scopes == {"all", "agent:technical-trader", "strategy:tech_pullback"}
        assert cal.latest(s, "agent:news-trader") is None

"""End to end on a throwaway DB: universe snapshot → EOD scan (forming) → incremental skip →
next bar confirms → a published rec moves it to paper_eligible → entered → exit_signal.
Also checks the template split: setup() and signals() never both report a symbol."""

from __future__ import annotations

import os
import secrets
from collections.abc import Iterator
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import Engine, create_engine, make_url, select, text
from sqlalchemy.orm import Session

from retcom_market.advisor import db as adb
from retcom_market.agents import lifecycle
from retcom_market.hist import db as hdb
from retcom_market.md import db as mdb
from retcom_market.scanner import universe
from retcom_market.scanner.bars import load_daily
from retcom_market.scanner.engine import run_eod
from retcom_market.strategies.base import Context
from retcom_market.strategies.templates import REGISTRY

IST = ZoneInfo("Asia/Kolkata")
D = Decimal
BO = REGISTRY["tech_52wk_breakout"]
URL = os.environ.get("TEST_DATABASE_URL")


def weekdays(end: date, n: int) -> list[date]:
    out, d = [], end
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d -= timedelta(days=1)
    return out[::-1]


DAYS = weekdays(date(2026, 12, 17), 300)
NEXT = date(2026, 12, 18)


def bar(sid: int, d: date, close: Decimal, vol: int) -> dict[str, object]:
    p = lambda x: int(x * 100)  # noqa: E731  # rupees -> paise
    return {
        "security_id": sid, "ts": datetime.combine(d, time(9, 15), IST).astimezone(UTC),
        "open_p": p(close - D("0.5")), "high_p": p(close + 1), "low_p": p(close - 1),
        "close_p": p(close), "volume": vol, "vintage": d,
    }  # fmt: skip


@pytest.fixture(scope="module")
def engine() -> Iterator[Engine]:
    if not URL:
        pytest.skip("TEST_DATABASE_URL not set")
    name = f"retcom_sc_{secrets.token_hex(5)}"
    admin = create_engine(URL, isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(text(f'CREATE DATABASE "{name}"'))
    eng = create_engine(make_url(URL).set(database=name))
    with eng.begin() as c:
        for sch in ("advisor", "hist", "md"):
            c.execute(text(f"CREATE SCHEMA {sch}"))
    for m in (adb.metadata, hdb.metadata, mdb.metadata):
        m.create_all(eng)
    with eng.begin() as c:
        c.execute(
            hdb.Security.__table__.insert(),  # type: ignore[attr-defined]
            [
                {"security_id": i, "exchange": "NSE", "token": str(i), "kind": "EQ",
                 "symbol": s, "series": "EQ", "name": s, "isin": None, "first_seen": DAYS[0],
                 "last_seen": DAYS[-1], "active": True}
                for i, s in ((1, "TREND"), (2, "FLAT"), (3, "ILLQ"))
            ],
        )  # fmt: skip
        c.execute(
            hdb.TradingDay.__table__.insert(),  # type: ignore[attr-defined]
            [{"day": d, "segment": "NSE_EQ", "kind": "normal", "source": "t"} for d in DAYS],
        )
        rows = []
        for i, d in enumerate(DAYS):
            rows.append(bar(1, d, D(100) + D("0.2") * i, 2_000_000))
            rows.append(bar(2, d, D(100), 2_000_000))
            rows.append(bar(3, d, D(100) + D("0.2") * i, 1_000))
        c.execute(hdb.Candle1d.__table__.insert(), rows)  # type: ignore[attr-defined]
    with Session(eng) as s, s.begin():
        lifecycle.ensure_versions(s, BO)  # bootstrap -> candidate
        lifecycle.move(s, BO.id, 1, "backtested", actor="engine", note="test")
        lifecycle.move(s, BO.id, 1, "paper", actor="user", note="test")
    yield eng
    eng.dispose()
    with admin.connect() as c:
        c.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
    admin.dispose()


def test_setup_and_signals_are_disjoint(engine: Engine) -> None:
    bars = load_daily(engine, ["TREND", "FLAT"], DAYS[-1])
    ctx = Context(datetime.now(UTC), DAYS[-1], bars, {}, fundamentals_mode="ignore")
    p = {x.name: x.default for x in BO.params}
    forming = {f.symbol for f in BO.setup(ctx, p)}  # type: ignore[attr-defined]
    confirmed = {s.symbol for s in BO.signals(ctx, p)}
    assert forming == {"TREND"} and not forming & confirmed  # FLAT fails "above SMA50"


def test_universe_reasons(engine: Engine) -> None:
    by = {m.symbol: m for m in universe.build(engine, DAYS[-1])}
    assert by["TREND"].included and by["TREND"].reason == "ok"
    assert by["ILLQ"].reason == "illiquid" and not by["ILLQ"].included
    assert by["TREND"].adv_inr_cr is not None and by["TREND"].adv_inr_cr > universe.ADV_MIN_CR


def _opp(engine: Engine) -> adb.Opportunity:
    with Session(engine) as s:
        return s.scalars(select(adb.Opportunity).where(adb.Opportunity.symbol == "TREND")).one()


def test_scan_lifecycle_end_to_end(engine: Engine) -> None:
    t0 = datetime(2026, 12, 17, 11, 0, tzinfo=UTC)
    sent: list[dict[str, object]] = []

    def capture(evs: list[dict[str, object]]) -> int:
        sent.extend(evs)
        return len(evs)

    [sm] = run_eod(engine, DAYS[-1], [BO], now=lambda: t0, publish=capture)  # type: ignore[arg-type]
    assert [(e.get("from_state"), e["to_state"]) for e in sent] == [(None, "forming")]
    assert sent[0]["schema_version"] == "opportunity-event.v1"
    assert (sm.status, sm.forming, sm.confirmed) == ("ok", 1, 0) and sm.moves == {"forming": 1}
    o = _opp(engine)
    assert o.state == "forming" and o.trigger.startswith("volume") and o.trigger_level is not None

    [again] = run_eod(engine, DAYS[-1], [BO], now=lambda: t0)
    assert again.status == "skipped" and again.note.startswith("no new bars")

    with engine.begin() as c:  # next session: new high on 3x volume
        c.execute(
            hdb.Candle1d.__table__.insert(),  # type: ignore[attr-defined]
            [bar(1, NEXT, D(100) + D("0.2") * 300, 6_000_000), bar(2, NEXT, D(100), 2_000_000)],
        )
        c.execute(
            hdb.TradingDay.__table__.insert(),  # type: ignore[attr-defined]
            {"day": NEXT, "segment": "NSE_EQ", "kind": "normal", "source": "t"},
        )
    t1 = datetime(2026, 12, 18, 11, 0, tzinfo=UTC)
    [sm2] = run_eod(engine, NEXT, [BO], now=lambda: t1)
    assert sm2.confirmed == 1 and sm2.moves == {"confirmed": 1}
    o = _opp(engine)
    assert o.state == "confirmed" and o.entry is not None and o.stop is not None
    assert o.stop < o.entry and o.valid_until is not None and o.valid_until > NEXT

    with Session(engine) as s, s.begin():
        s.add(adb.Run(id="r1", type="eod", started_at=t1, status="done"))
        s.add(
            adb.Recommendation(
                id="rec-1", run_id="r1", strategy_id=BO.id, strategy_version=1,
                timeframe="swing", symbol="TREND", exchange="NSE", segment="delivery",
                side="buy", entry_type="stop", entry=o.entry, stop_loss=o.stop, targets=[],
                quantity=1, lots=0, lot_size=1, reward_risk=D(2), costs_est_inr=D(1),
                risk_inr=D(5), risk_pct=D("0.1"), confidence_score=D(60),
                confidence_band="medium", valid_until=t1 + timedelta(days=3),
                status="proposed", record={}, phase="new", created_at=t1, published=True,
            )
        )  # fmt: skip
    for status, want in (
        ("proposed", "paper_eligible"),
        ("open", "paper_entered"),
        ("closed", "exit_signal"),
    ):
        with Session(engine) as s, s.begin():
            s.get(adb.Recommendation, "rec-1").status = status  # type: ignore[union-attr]
        run_eod(engine, NEXT, [BO], now=lambda: t1)
        o = _opp(engine)
        assert o.state == want and o.rec_id == "rec-1"
    assert o.closed_at is not None
    with Session(engine) as s:
        trail = [
            e.to_state
            for e in s.scalars(
                select(adb.OpportunityEvent)
                .where(adb.OpportunityEvent.opportunity_id == o.id)
                .order_by(adb.OpportunityEvent.id)
            )
        ]
    assert trail == ["forming", "confirmed", "paper_eligible", "paper_entered", "exit_signal"]


def test_strategies_without_a_trading_version_are_skipped(engine: Engine) -> None:
    other = REGISTRY["tech_pullback"]
    [sm] = run_eod(engine, NEXT, [other])
    assert sm.status == "skipped" and sm.note.startswith("lifecycle:")

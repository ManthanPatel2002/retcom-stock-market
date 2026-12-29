"""Prices for open paper trades and the history cache behind the market regime."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import create_engine, insert

from retcom_market.advisor import datasvc, paperbars
from retcom_market.advisor.costs import Segment
from retcom_market.advisor.data import market as mk
from retcom_market.advisor.indicators import Bar
from retcom_market.advisor.paper import PaperInput, simulate
from retcom_market.advisor.rules import default_rules
from retcom_market.md import bulk
from retcom_market.md import db as mdb
from retcom_market.md.smartapi import SmartApiError

IST = ZoneInfo("Asia/Kolkata")
D = Decimal
DAY = date(2026, 12, 28)
EXP = date(2027, 1, 5)


def at(d: date, h: int, m: int = 0) -> datetime:
    return datetime(d.year, d.month, d.day, h, m, tzinfo=IST)


def bar(ts: datetime, px: str, vol: int = 100) -> Bar:
    return Bar(ts, D(px), D(px), D(px), D(px), vol)


def rec(**kw: Any) -> Any:
    base: dict[str, Any] = {
        "id": "r1", "symbol": "ABC", "timeframe": "swing", "segment": "delivery", "side": "buy",
        "entry": D(100), "created_at": at(DAY, 21, 20), "record": {},
    }  # fmt: skip
    return SimpleNamespace(**{**base, **kw})


def spread(**kw: Any) -> Any:
    legs = [
        {"side": "buy", "option_type": "CE", "strike": "25300", "ratio": 1},
        {"side": "sell", "option_type": "CE", "strike": "25500", "ratio": 1},
    ]
    cand = {"instrument": {"expiry": EXP.isoformat(), "strike": "25300", "option_type": "CE"},
            "legs": legs}  # fmt: skip
    return rec(symbol="NIFTY", segment="options", record={"candidate": cand}, **kw)


def test_net_premium_uses_only_minutes_in_which_every_leg_traded() -> None:
    t = [at(DAY, 10, m) for m in range(3)]
    a = [bar(t[0], "120"), bar(t[1], "130"), bar(t[2], "125")]
    b = [bar(t[0], "50"), bar(t[2], "45", 7)]
    net = paperbars.combine([(1, a), (-1, b)], credit=False)
    assert [(x.ts, x.close, x.volume) for x in net] == [(t[0], D(70), 100), (t[2], D(80), 7)]
    credit = paperbars.combine([(-1, a), (1, b)], credit=True)
    assert [x.close for x in credit] == [D(70), D(80)]
    assert paperbars.combine([], credit=False) == []


def test_days_are_built_only_when_finished() -> None:
    nxt = DAY + timedelta(days=1)
    bars = [bar(at(DAY, 10), "5"), bar(at(DAY, 15), "9"), bar(at(nxt, 10), "7")]
    (d,) = paperbars.per_day(bars, at(nxt, 12))
    assert (d.open, d.high, d.low, d.close, d.ts) == (D(5), D(9), D(5), D(9), at(DAY, 0))
    assert len(paperbars.per_day(bars, at(nxt, 17))) == 2


class Broker:
    def __init__(self, data: dict[str, list[Bar]], busy: int = 0) -> None:
        self.data, self.busy = data, busy
        self.asked: list[str] = []

    async def candles(self, ex: str, tok: str, iv: str, a: datetime, b: datetime) -> list[Bar]:
        self.asked.append(tok)
        if self.busy:
            self.busy -= 1
            raise SmartApiError("rate_limited")
        return [x for x in self.data[tok] if a <= x.ts <= b]


@pytest.fixture
def master(tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> Any:
    eng = create_engine(f"sqlite:///{tmp_path}/m.db").execution_options(
        schema_translate_map={"md": None}
    )
    mdb.Base.metadata.create_all(eng, tables=[mdb.Instrument.__table__])  # type: ignore[list-item]
    base = {"exchange": "NFO", "kind": "CE", "underlying": "NIFTY", "lot_size": 65,
            "tick_size": D("0.05"), "expiry": EXP, "updated_at": at(DAY, 9),
            "settlement": "cash"}  # fmt: skip
    cols = set(mdb.Instrument.__table__.columns.keys())
    with eng.begin() as c:
        for tok, k in (("1", 25300), ("2", 25500)):
            row = {**base, "token": tok, "symbol": f"N{k}", "strike": D(k)}
            row["active"] = False  # expired contracts leave the live list but keep their token
            c.execute(insert(mdb.Instrument).values({k: v for k, v in row.items() if k in cols}))
    monkeypatch.setattr(bulk, "universe", lambda e: [bulk.Job("ABC", "NSE", "9")])
    return eng


def test_minutes_for_stocks_and_option_legs(master: Any) -> None:
    async def sleep(s: float) -> None: ...

    d1 = DAY + timedelta(days=1)
    now = at(d1, 16, 30)
    data = {
        "9": [bar(at(DAY, 9, 50), "101"), bar(at(DAY, 9, 51), "102")],
        "1": [bar(at(d1, 10), "120"), bar(at(d1, 11), "150")],
        "2": [bar(at(d1, 10), "50"), bar(at(d1, 11), "60")],
    }
    net = Broker(data, busy=1)
    recs = [
        rec(id="s", timeframe="intraday", created_at=at(DAY, 9, 46)),
        spread(id="o"),
        spread(id="o2"),
        rec(id="x", symbol="NOPE", timeframe="intraday"),
    ]
    got = asyncio.run(paperbars.fetch_minutes(net, recs, master, now, sleep))
    assert [b.close for b in got["s"]] == [D(101), D(102)]
    assert [(b.open, b.high, b.close) for b in got["o"]] == [(D(70), D(90), D(90))]
    assert got["o2"] == got["o"] and "x" not in got
    assert net.asked == ["9", "9", "1", "2"]  # asked again when busy, never twice for one leg


def test_daily_trades_see_final_unsplit_bars_only(monkeypatch: pytest.MonkeyPatch) -> None:
    d1 = DAY + timedelta(days=1)
    ok = [bar(at(DAY, 0), "100"), bar(at(d1, 0), "90")]
    split = [bar(at(DAY, 0), "50"), bar(at(d1, 0), "51")]
    monkeypatch.setattr(paperbars, "_daily", lambda r, e, n: {"ABC": ok, "SPL": split})
    monkeypatch.setattr(
        "retcom_market.md.settings.MdSettings",
        lambda: SimpleNamespace(database_url=SimpleNamespace(get_secret_value=lambda: "sqlite://")),
    )
    hist = {"OLD": mk.History("OLD", "t", ok)}
    recs = [rec(id=s, symbol=s) for s in ("ABC", "SPL", "OLD", "GONE")]
    noon = paperbars.bars_for(recs, at(d1, 12), lambda: hist)
    assert [len(noon(r) or []) for r in recs] == [1, 0, 1, 0]  # today's bar is still forming
    late = paperbars.bars_for(recs, at(d1, 17), lambda: hist)
    assert [len(late(r) or []) for r in recs] == [2, 0, 2, 0]
    assert paperbars.bars_for([], at(d1, 17), lambda: 1 / 0)(recs[0]) is None  # type: ignore[arg-type, return-value]


def test_open_options_are_closed_on_expiry_day() -> None:
    days = [bar(at(date(2027, 1, d), 0), "70") for d in (1, 4, 5)]
    inp = PaperInput(
        side="buy", entry_type="limit", entry=D(70), stop=D(35), targets=((D(150), 100),),
        quantity=65, created_at=at(date(2026, 12, 31), 21), valid_until=at(date(2027, 1, 4), 15),
        timeframe="swing", segment=Segment.OPTIONS, holding_days_max=20,
        impact_cost_pct=D("0.05"), invalidation_rule="CLOSE_BELOW(35)", last_day=EXP,
    )  # fmt: skip
    res = simulate(inp, days, default_rules())
    assert (res.status, res.exit_reason, res.exit_at) == ("closed", "expiry", days[-1].ts)


class Source:
    def __init__(self, bars: list[Bar]) -> None:
        self.bars, self.calls = bars, 0

    def histories(self, tickers: Mapping[str, str], period: str) -> dict[str, mk.History]:
        self.calls += 1
        return {k: mk.History(k, v, list(self.bars)) for k, v in tickers.items()}


def test_a_failed_download_is_never_reused(tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(datasvc, "_cache_path", lambda k: tmp_path / f"{k}.json")
    full = [bar(datetime(2026, 12, 28, tzinfo=UTC), "100")]
    angel, yahoo = Source([]), Source([])
    monkeypatch.setattr(datasvc, "angel_fetcher", lambda: angel)
    monkeypatch.setattr(mk, "YahooDaily", lambda: yahoo)
    want = {"NIFTY": "^NSEI"}
    assert not datasvc.histories("index", want)[0]["NIFTY"].bars
    assert not (tmp_path / "index.json").exists()
    yahoo.bars = full  # second source, kept for a short time only
    assert datasvc.histories("index", want)[0]["NIFTY"].bars == full
    assert datasvc.source_of("index") == "yahoo"
    n = angel.calls
    datasvc.histories("index", want)
    assert angel.calls == n
    monkeypatch.setattr(datasvc, "FALLBACK_TTL_S", 0)
    angel.bars = full
    datasvc.histories("index", want)
    assert angel.calls == n + 1 and datasvc.source_of("index") == "angel"

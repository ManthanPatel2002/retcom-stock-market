"""Option chain from Angel One: ATM window, IV parsing, quote mapping, chain build, failures."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import Engine, create_engine, event, insert

from retcom_market.advisor import options as op
from retcom_market.advisor.data import angel_options as ao
from retcom_market.md import db as mdb
from retcom_market.md.smartapi import FullQuote, SmartApiError

D = Decimal
EXP = date(2026, 12, 8)
TODAY = date(2026, 12, 7)


def contract(k: int, kind: str) -> ao.Contract:
    return ao.Contract(f"{k}{kind}", D(k), kind, 65)


def fq(tok: str, bid: str, ask: str, oi: int = 6500, vol: int = 650) -> FullQuote:
    return FullQuote.model_validate(
        {
            "exchange": "NFO",
            "symbolToken": tok,
            "ltp": bid,
            "opnInterest": oi,
            "tradeVolume": vol,
            "depth": {
                "buy": [{"price": bid, "quantity": 65}],
                "sell": [{"price": ask, "quantity": 65}],
            },
        }
    )


def test_around_atm_picks_n_each_side() -> None:
    cs = [contract(k, t) for k in range(25000, 26100, 100) for t in ("CE", "PE")]
    got = ao.around_atm(cs, D("25735"), 2)
    assert sorted({c.strike for c in got}) == [D(k) for k in (25500, 25600, 25700, 25800, 25900)]
    assert ao.around_atm([], D(1), 2) == []
    edge = ao.around_atm(cs, D("24000"), 2)  # spot below all strikes: window clipped at the edge
    assert sorted({c.strike for c in edge}) == [D(25000), D(25100), D(25200)]


def test_greeks_iv_skips_bad_rows() -> None:
    rows = [
        {"strikePrice": "25700.000000", "optionType": "CE", "impliedVolatility": "14.2"},
        {"strikePrice": "25700", "optionType": "PE", "impliedVolatility": "-1"},
        {"strikePrice": "x", "optionType": "CE", "impliedVolatility": "10"},
        {"strikePrice": "25800", "optionType": "FUT", "impliedVolatility": "10"},
    ]
    assert ao.greeks_iv(rows) == {(D(25700), "CE"): D("14.2")}


def test_to_quote_lots_and_missing() -> None:
    q = ao.to_quote(fq("1", "100", "102", oi=13000, vol=650), 65, D(14))
    assert (q.bid, q.ask, q.oi, q.volume, q.oi_change, q.iv) == (D(100), D(102), 200, 10, 0, D(14))
    assert q.mid == D(101)
    empty = ao.to_quote(None, 65, None)
    assert empty.mid is None and empty.oi == 0


def test_build_chain_pairs_ce_pe_and_sorts() -> None:
    cs = [
        contract(25800, "CE"),
        contract(25700, "PE"),
        contract(25700, "CE"),
        contract(25900, "CE"),
    ]
    quotes = {"25700CE": fq("25700CE", "120", "121"), "25700PE": fq("25700PE", "90", "91")}
    ch = ao.build_chain("NIFTY", D("25735"), cs, quotes, {(D(25700), "CE"): D(13)})
    assert [s.strike for s in ch.strikes] == [D(25700)]  # 25800/25900 lack a PE leg
    assert ch.lot_size == 65 and ch.is_index and ch.strikes[0].call.iv == D(13)
    assert ch.strikes[0].put.iv is None
    with pytest.raises(ao.OptionDataError):
        ao.build_chain("NIFTY", D(1), [], {}, {})


@pytest.fixture
def eng() -> Iterator[Engine]:
    e = create_engine("sqlite://")

    @event.listens_for(e, "connect")
    def _attach(conn: Any, _rec: Any) -> None:
        conn.execute("ATTACH DATABASE ':memory:' AS md")

    mdb.Instrument.__table__.create(e)  # type: ignore[attr-defined]
    now = datetime(2026, 12, 7, tzinfo=UTC)
    with e.begin() as c:
        for exp in (date(2026, 12, 1), EXP, date(2026, 12, 15)):
            for k in range(25500, 26000, 100):
                for kind in ("CE", "PE"):
                    c.execute(
                        insert(mdb.Instrument),
                        {
                            "token": f"{exp.day}{k}{kind}",
                            "exchange": "NFO",
                            "kind": kind,
                            "symbol": f"NIFTY{k}{kind}",
                            "underlying": "NIFTY",
                            "name": "NIFTY",
                            "lot_size": 65,
                            "tick_size": D("0.05"),
                            "expiry": exp,
                            "strike": D(k),
                            "multiplier": D(1),
                            "settlement": "cash",
                            "active": True,
                            "updated_at": now,
                        },
                    )
    yield e
    e.dispose()


class FakeClient:
    def __init__(self, greeks_fail: bool = False, spot: str = "25735") -> None:
        self.greeks_fail, self.spot = greeks_fail, spot
        self.full_batches: list[int] = []
        self.greek_args: tuple[str, str] | None = None
        self.closed = False

    async def login(self) -> None:
        return None

    async def logout(self) -> None:
        return None

    async def close(self) -> None:
        self.closed = True

    async def quotes(self, mode: str, et: dict[str, list[str]]) -> list[FullQuote]:
        if mode == "LTP":
            return [
                FullQuote.model_validate(
                    {"exchange": "NSE", "symbolToken": "99926000", "ltp": self.spot}
                )
            ]
        toks = next(iter(et.values()))
        self.full_batches.append(len(toks))
        return [fq(t, "50", "51") for t in toks]

    async def option_greeks(self, u: str, exp: str) -> list[dict[str, Any]]:
        self.greek_args = (u, exp)
        if self.greeks_fail:
            raise SmartApiError("rate_limited")
        return [{"strikePrice": "25700", "optionType": "CE", "impliedVolatility": "12"}]


def test_chain_uses_nearest_master_expiry_and_batches(eng: Engine) -> None:
    fc = FakeClient()
    got = asyncio.run(ao.AngelOptions(eng, lambda: fc).chain("nifty", TODAY, strikes_each_side=2))
    assert got.expiry == EXP and not got.oi_change_available
    assert [s.strike for s in got.chain.strikes] == [
        D(k) for k in (25500, 25600, 25700, 25800, 25900)
    ]
    assert fc.full_batches == [10] and fc.greek_args == ("NIFTY", "08DEC2026") and fc.closed
    summ = op.summary(got.chain)
    assert summ["spot"] == "25735" and summ["pcr_oi"] == "1.00"


def test_chain_without_greeks_still_builds(eng: Engine) -> None:
    got = asyncio.run(
        ao.AngelOptions(eng, lambda: FakeClient(greeks_fail=True)).chain("NIFTY", TODAY)
    )
    assert all(s.call.iv is None for s in got.chain.strikes)


def test_chain_errors(eng: Engine) -> None:
    with pytest.raises(ao.OptionDataError, match="unsupported"):
        asyncio.run(ao.AngelOptions(eng, lambda: FakeClient()).chain("RELIANCE", TODAY))
    with pytest.raises(ao.OptionDataError, match="no_expiry"):
        asyncio.run(ao.AngelOptions(eng, lambda: FakeClient()).chain("NIFTY", date(2027, 1, 1)))
    with pytest.raises(ao.OptionDataError, match="no_spot"):
        asyncio.run(ao.AngelOptions(eng, lambda: FakeClient(spot="0")).chain("NIFTY", TODAY))

"""Point-in-time universe (strategies/universe.py): strict import, intervals from snapshots,
per-day selection in the engine, survivorship disclosure in the manifest. Synthetic data."""

from __future__ import annotations

import os
from collections.abc import Sequence
from datetime import date, datetime, time, timedelta
from decimal import Decimal as D
from pathlib import Path

import pytest
from sqlalchemy import create_engine, delete, text

from retcom_market.advisor.indicators import Bar
from retcom_market.advisor.rules import load_rules
from retcom_market.strategies import engine, evaluate
from retcom_market.strategies import universe as U
from retcom_market.strategies.base import Context, Param, Params, Signal, Style, Timeframe
from retcom_market.strategies.engine import Dataset

D0 = date(2024, 1, 1)
CSV_HEAD = "name,exchange,token,is_index,valid_from,valid_to,source_ref\n"


def hist(rows: str, cf: date = D0, ct: date = date(2024, 12, 31)) -> U.UniverseHistory:
    return U.import_csv(CSV_HEAD + rows, name="fo", covers_from=cf, covers_to=ct, source="test")


def test_csv_import_is_strict() -> None:
    h = hist("AAA,NSE,1,false,2024-01-01,2024-03-01,list-1\nBBB,NSE,2,false,2024-02-01,,list-2\n")
    assert h.on(date(2024, 1, 15)) == {"AAA"} and h.on(date(2024, 2, 15)) == {"AAA", "BBB"}
    assert h.on(date(2024, 3, 1)) == {"BBB"}  # valid_to is exclusive
    bad = {
        "wrong columns": "name,exchange,token\nAAA,NSE,1\n",
        "bad date": CSV_HEAD + "AAA,NSE,1,false,2024-13-01,,x\n",
        "flag": CSV_HEAD + "AAA,NSE,1,maybe,2024-01-01,,x\n",
        "token": CSV_HEAD + "AAA,NSE,1a,false,2024-01-01,,x\n",
        "order": CSV_HEAD + "AAA,NSE,1,false,2024-03-01,2024-02-01,x\n",
        "overlap": CSV_HEAD + "AAA,NSE,1,false,2024-01-01,,x\nAAA,NSE,1,false,2024-05-01,,y\n",
        "outside": CSV_HEAD + "AAA,NSE,1,false,2023-06-01,,x\n",
        "two tokens": CSV_HEAD + "AAA,NSE,1,false,2024-01-01,,x\nAAA,NSE,9,false,2024-06-01,,y\n",
    }
    for why, text_ in bad.items():
        with pytest.raises(U.UniverseError):
            U.import_csv(text_, name="fo", covers_from=D0, covers_to=date(2024, 12, 31), source="t")
        assert why  # each case is a separate refusal


def test_canonical_file_round_trip_and_unknown_fields(tmp_path: Path) -> None:
    h = hist("BBB,NSE,2,false,2024-02-01,,b\nAAA,NSE,1,false,2024-01-01,2024-03-01,a\n")
    p = tmp_path / "u.json"
    d1 = U.save(h, p, "2026-12-12T00:00:00Z")
    again = U.load(p)
    assert again == h and again.digest() == d1
    U.save(again, tmp_path / "u2.json", "2027-01-01T00:00:00Z")  # created_at is not identity
    assert U.load(tmp_path / "u2.json").digest() == d1
    p.write_text(p.read_text().replace('"source":', '"extra": 1, "source":'))
    with pytest.raises(U.UniverseError, match="unknown fields"):
        U.load(p)


def test_intervals_from_dated_snapshots() -> None:
    snaps = {
        date(2024, 1, 1): {"AAA", "BBB"},
        date(2024, 4, 1): {"AAA"},  # BBB dropped
        date(2024, 7, 1): {"AAA", "BBB"},  # BBB back
    }
    inst = {"AAA": ("NSE", "1", False), "BBB": ("NSE", "2", False)}
    h = U.from_snapshots("NIFTY50", snaps, inst, "test")
    b = [m for m in h.members if m.name == "BBB"]
    assert [(m.valid_from, m.valid_to) for m in b] == [
        (date(2024, 1, 1), date(2024, 4, 1)),
        (date(2024, 7, 1), None),
    ]
    assert h.covers_to == date(2024, 7, 1)
    with pytest.raises(U.UniverseError, match="no instrument"):
        U.from_snapshots("X", {D0: {"ZZZ"}}, inst, "test")


def bars(n: int) -> list[Bar]:
    from retcom_market.strategies.engine import IST

    out = []
    for i in range(n):
        d = D0 + timedelta(days=i)
        ts = datetime.combine(d, time(0, 0), IST)
        out.append(Bar(ts, D(100), D(101), D(99), D(100), 1000))
    return out


class Probe:
    """Records which stocks the engine offered on each day; never trades."""

    id = "probe"
    agent = "technical-trader"
    style: Style = "swing"
    timeframe: Timeframe = "1d"
    decide_at = time(15, 45)
    needs: frozenset[str] = frozenset()
    params: tuple[Param, ...] = ()

    def __init__(self) -> None:
        self.seen: dict[date, list[str]] = {}

    def signals(self, ctx: Context, p: Params) -> Sequence[Signal]:
        self.seen[ctx.day] = sorted(ctx.bars)
        return []


def test_engine_offers_only_members_and_falls_back_outside_coverage() -> None:
    h = hist(
        "AAA,NSE,1,false,2024-01-01,2024-01-10,a\nBBB,NSE,2,false,2024-01-05,,b\n",
        cf=D0,
        ct=date(2024, 1, 15),
    )
    data = Dataset(
        daily={"AAA": bars(30), "BBB": bars(30)},
        index={"NIFTY": bars(30)},
        universe=[("AAA", "NSE", "1", False), ("BBB", "NSE", "2", False)],
        universe_source="universe_history",
        membership=h,
    )
    p = Probe()
    engine.run(p, data, load_rules(), D0, date(2024, 1, 20))
    assert p.seen[date(2024, 1, 2)] == ["AAA"]
    assert p.seen[date(2024, 1, 7)] == ["AAA", "BBB"]
    assert p.seen[date(2024, 1, 12)] == ["BBB"]  # AAA left on the 10th (exclusive)
    assert p.seen[date(2024, 1, 18)] == ["AAA", "BBB"]  # outside coverage: static list
    window = {"start": D0, "end": date(2024, 1, 20), "warm_up_start": D0}
    m = evaluate.lineage("probe", {}, {}, data=data, strategy=p, window=window, trades=[])
    u = m["universe"]
    assert u["survivorship_biased"] is True and u["point_in_time"]["days_static_fallback"] == 5
    assert u["point_in_time"]["days_point_in_time"] == 15 and u["source"] == "universe_history"
    covered = {"start": D0, "end": date(2024, 1, 15), "warm_up_start": D0}
    m2 = evaluate.lineage("probe", {}, {}, data=data, strategy=p, window=covered, trades=[])
    assert m2["universe"]["survivorship_biased"] is False
    assert not any("survivorship" in c for c in m2["reproducibility"]["caveats"])


URL = os.environ.get("TEST_DATABASE_URL")


@pytest.mark.db
@pytest.mark.skipif(not URL, reason="TEST_DATABASE_URL not set")
def test_history_from_the_hist_schema_in_a_throwaway_database() -> None:
    from retcom_market.hist import db as hdb

    eng = create_engine(URL or "")
    with eng.begin() as c:
        c.execute(text("CREATE SCHEMA IF NOT EXISTS hist"))
    hdb.metadata.create_all(eng, tables=[hdb.Security.__table__, hdb.IndexMembership.__table__])
    sec, im = hdb.Security.__table__, hdb.IndexMembership.__table__
    rows = [("UTSTA", "990001"), ("UTSTB", "990002")]
    try:
        with eng.begin() as c:
            c.execute(
                sec.insert(),
                [
                    {
                        "exchange": "NSE",
                        "token": t,
                        "kind": "EQ",
                        "symbol": s,
                        "series": "EQ",
                        "name": s,
                        "first_seen": D0,
                        "last_seen": D0,
                        "active": True,
                    }
                    for s, t in rows
                ],
            )
            c.execute(
                im.insert(),
                [
                    {"index_code": "UT_IDX", "as_of": D0, "symbol": "UTSTA", "source_ref": "f1"},
                    {"index_code": "UT_IDX", "as_of": D0, "symbol": "UTSTB", "source_ref": "f1"},
                    {
                        "index_code": "UT_IDX",
                        "as_of": date(2024, 6, 1),
                        "symbol": "UTSTA",
                        "source_ref": "f2",
                    },
                ],
            )
        h = U.from_hist_db(eng, "UT_IDX")
        assert h.on(date(2024, 3, 1)) == {"UTSTA", "UTSTB"} and h.on(date(2024, 6, 1)) == {"UTSTA"}
        assert {m.token for m in h.members} == {"990001", "990002"}
    finally:
        with eng.begin() as c:
            c.execute(delete(im).where(im.c.index_code == "UT_IDX"))
            c.execute(delete(sec).where(sec.c.token.in_(["990001", "990002"])))
        eng.dispose()

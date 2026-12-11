"""hist pure logic: paise conversion, windows, quality flags, schedule, parsers, lag rule."""

from __future__ import annotations

import itertools
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from retcom_market.hist import importers, report, schedule
from retcom_market.hist.__main__ import next_chunk
from retcom_market.hist.prices import (
    BarRow,
    daily_windows,
    listed_inside,
    minute_windows,
    quality_flags,
    to_paise,
    to_rows,
)
from retcom_market.hist.runner import download_daily
from retcom_market.hist.store import Sec, split_symbol
from retcom_market.md.candles import Candle

D = Decimal
T0 = datetime(2024, 1, 2, 3, 45, tzinfo=UTC)


def bar(ts: datetime, close: int, o: int | None = None) -> BarRow:
    o = close if o is None else o
    return BarRow(ts, o, max(o, close), min(o, close), close, 10)


# ------------------------------------------------------------------ paise
@pytest.mark.parametrize(
    ("px", "paise", "rounded"),
    [
        (D("0"), 0, False),
        (D("28.2"), 2820, False),
        (D("1328.45"), 132845, False),
        (D("10.005"), 1001, True),  # HALF_UP
        (D("10.004"), 1000, True),
        (D("-1.25"), -125, False),  # negative passes through (rejected earlier by the parser)
    ],
)
def test_to_paise(px: Decimal, paise: int, rounded: bool) -> None:
    assert to_paise(px) == (paise, rounded)


def test_to_rows_dedupes_sorts_and_counts_rounding() -> None:
    c1 = Candle(T0 + timedelta(minutes=1), D("1"), D("2"), D("1"), D("1.5"), 5)
    c0 = Candle(T0, D("1.001"), D("2"), D("1"), D("1.5"), 5)
    c0b = Candle(T0, D("1"), D("2"), D("1"), D("1.6"), 7)  # same ts, later wins
    rows, rounded = to_rows([c1, c0, c0b])
    assert [r.ts for r in rows] == [T0, T0 + timedelta(minutes=1)]
    assert rows[0].close_p == 160 and rows[0].volume == 7
    assert rounded == 1


# ------------------------------------------------------------------ windows
def test_daily_windows_cover_2000_to_today_newest_first() -> None:
    ws = daily_windows(date(2026, 12, 7))
    assert len(ws) == 5
    assert ws[0][1] > ws[-1][1]
    assert ws[-1][0].date() == date(2000, 1, 1)
    for (a_new, _b), (_a_old, b_old) in itertools.pairwise(ws):
        assert b_old + timedelta(minutes=1) == a_new  # contiguous, no overlap
    assert all((b - a).days < 2000 for a, b in ws)


def test_minute_windows_rules() -> None:
    today = date(2026, 12, 7)
    assert minute_windows(2016, "EQ", today, None) == []  # stocks: no 1m before 2017
    assert minute_windows(2015, "IDX", today, None)  # indices from 2015
    ws = minute_windows(2024, "EQ", today, None)
    assert len(ws) == 14  # 366 days / 28
    assert all((b - a) < timedelta(days=28) for a, b in ws)
    listed = minute_windows(2024, "EQ", today, date(2024, 11, 20))
    assert listed[0][0].date() == date(2024, 11, 20) and len(listed) == 2
    assert minute_windows(2027, "EQ", today, None) == []
    cur = minute_windows(2026, "EQ", today, None)
    assert cur[-1][1].date() == today


def test_listed_inside() -> None:
    w = datetime(2020, 1, 1, tzinfo=UTC)
    assert listed_inside(w, [])
    assert not listed_inside(w, [bar(w + timedelta(days=3), 100)])
    assert listed_inside(w, [bar(w + timedelta(days=40), 100)])


def test_quality_flags() -> None:
    rows = [
        bar(T0, 100),
        bar(T0 + timedelta(minutes=1), 125),  # +25% jump
        bar(T0.replace(hour=12), 125),  # 17:30 IST: off session
        bar(T0 + timedelta(minutes=2), 0, 0),  # zero price
    ]
    f = quality_flags(rows, intraday=True)
    assert (f.jumps, f.off_session, f.zero_price) == (1, 1, 1)
    assert quality_flags(rows, intraday=False).off_session == 0


# ------------------------------------------------------------------ download_daily
async def test_download_daily_stops_at_listing_and_walks_past_empty() -> None:
    calls: list[datetime] = []
    listed = datetime(2019, 6, 3, 18, 30, tzinfo=UTC)

    async def fetch(ex: str, tok: str, iv: str, a: datetime, b: datetime) -> list[Candle]:
        calls.append(a)
        if b < listed:
            return []
        start = max(a, listed)
        return [Candle(start + timedelta(days=i), D(10), D(11), D(9), D(10), 1) for i in range(3)]

    sec = Sec(1, "NSE", "1", "EQ", "X", None)
    rows = await download_daily(fetch, sec, date(2026, 12, 7))
    assert len(calls) == 2  # newest window, then the listing window; never 2000-2014
    assert rows[0].ts == listed

    async def empty_then_data(ex: str, tok: str, iv: str, a: datetime, b: datetime) -> list[Candle]:
        calls.append(a)
        if a.year > 2016:
            return []  # delisted years ago: newest windows empty
        return [Candle(a + timedelta(days=1), D(5), D(6), D(4), D(5), 1)]

    calls.clear()
    rows = await download_daily(empty_then_data, sec, date(2026, 12, 7))
    assert rows and len(calls) >= 3


# ------------------------------------------------------------------ schedule
def test_schedule_covers_every_year_once() -> None:
    assert set(schedule.NIGHTS) == set(range(1, schedule.LAST_NIGHT + 1))
    for uni in ("n500", "rest"):
        years = [
            y
            for tasks in schedule.NIGHTS.values()
            for t in tasks
            if t.universe == uni and t.interval == "ONE_MINUTE"
            for y in (t.years or ())
        ]
        assert sorted(years) == list(range(2017, 2027)), uni
    assert schedule.periods(schedule.Task("eq_all", "ONE_DAY")) == ["all"]
    assert schedule.periods(schedule.Task("n500", "ONE_MINUTE", (2026, 2025))) == ["2026", "2025"]


def test_split_symbol() -> None:
    assert split_symbol("RELIANCE-EQ") == ("RELIANCE", "EQ")
    assert split_symbol("BAJAJ-AUTO-EQ") == ("BAJAJ-AUTO", "EQ")
    assert split_symbol("MIEL-SM") == ("MIEL", "SM")
    assert split_symbol("Nifty 50") == ("Nifty 50", "")


def test_next_chunk_resumes_then_advances() -> None:
    assert next_chunk(0, 0) == 1  # nothing planned yet
    assert next_chunk(1, 3360) == 1  # unfinished chunk is resumed
    assert next_chunk(1, 0) == 2
    assert next_chunk(15, 0) == 16  # after the last chunk: daily update
    assert next_chunk(16, 0) == 16


# ------------------------------------------------------------------ corporate actions
@pytest.mark.parametrize(
    ("text", "kind", "factor", "cash"),
    [
        ("Bonus 1:1", "bonus", D("0.5"), None),
        ("Bonus 3:2", "bonus", D(2) / D(5), None),
        (
            "Face Value Split (Sub-Division) - From Rs 10/- Per Share To Rs 2/- Per Share",
            "split",
            D("0.2"),
            None,
        ),
        ("Interim Dividend - Rs 2.50 Per Share", "dividend", None, D("2.50")),
        ("Final Dividend - Re 1 Per Share", "dividend", None, D("1")),
        ("Rights 1:5 @ Premium Rs 100/-", "rights", None, None),
        ("Buy Back", "buyback", None, None),
        ("Annual General Meeting", "other", None, None),
    ],
)
def test_parse_purpose(text: str, kind: str, factor: Decimal | None, cash: Decimal | None) -> None:
    (a,) = importers.parse_purpose(text)
    assert a.kind == kind and a.price_factor == factor and a.cash == cash


def test_parse_purpose_combined_and_bad_ratio() -> None:
    acts = importers.parse_purpose(
        "Final Dividend - Rs 8 Per Share / Special Dividend - Rs 3 Per Share"
    )
    assert [a.cash for a in acts] == [D(8), D(3)]
    with pytest.raises(importers.ImportError_):
        importers.parse_purpose("Bonus 0:1")


def test_csv_rejects_unknown_and_missing_columns(tmp_path: Path) -> None:
    p = tmp_path / "ca.csv"
    p.write_text("SYMBOL,SERIES,PURPOSE,EX-DATE,SECRET\nA,EQ,Bonus 1:1,01-Jan-2024,x\n")
    with pytest.raises(importers.ImportError_, match="unknown"):
        importers._csv(p, importers.CA_REQUIRED, importers.CA_OPTIONAL)
    p.write_text("SYMBOL,SERIES,PURPOSE\nA,EQ,Bonus 1:1\n")
    with pytest.raises(importers.ImportError_, match="missing"):
        importers._csv(p, importers.CA_REQUIRED, importers.CA_OPTIONAL)
    p.write_text('"SYMBOL ","Series","PURPOSE","EX-DATE"\nA,EQ,Bonus 1:1,01-Jan-2024\n')
    assert importers._csv(p, importers.CA_REQUIRED, importers.CA_OPTIONAL)[0]["SYMBOL"] == "A"


# ------------------------------------------------------------------ fundamentals
def test_available_at_lag_rule() -> None:
    # Quarter ending 30 Jun: 45 days -> 14 Aug; available from 15 Aug 00:00 IST.
    assert importers.available_at("Q", date(2024, 6, 30)) == datetime(
        2024, 8, 14, 18, 30, tzinfo=UTC
    )
    # March quarter and annual: 60 days -> 30 May; available 31 May 00:00 IST.
    assert importers.available_at("Q", date(2024, 3, 31)) == datetime(
        2024, 5, 30, 18, 30, tzinfo=UTC
    )
    assert importers.available_at("Y", date(2024, 3, 31)) == importers.available_at(
        "Q", date(2024, 3, 31)
    )


def screener_rows() -> list[list[object]]:
    y1, y2 = datetime(2023, 3, 31), datetime(2024, 3, 31)
    q1 = datetime(2024, 6, 30)
    return [
        ["COMPANY NAME", "Reliance Industries"],
        ["Number of shares", 13532472634],
        ["Market Capitalization", 1800000.5],
        [None],
        ["PROFIT & LOSS"],
        ["Report Date", y1, y2],
        ["Sales", 877834.0, 899041.0],
        ["Net profit", 74088.0, None],
        ["Quarters"],
        ["Report Date", q1],
        ["Sales", 231784.0],
        ["BALANCE SHEET"],
        ["Report Date", y1, y2],
        ["No. of Equity Shares", 6765898444, 6766109014],
        ["Face value", 10, 10],
        ["CASH FLOW:"],
        ["Report Date", y1, y2],
        ["Cash from Operating Activity", 115032.0, 158788.0],
        ["PRICE:", 2340.5, 2971.6],
        ["DERIVED:"],
        ["Adjusted Equity Shares in Cr", 676.6, 676.6],
    ]


def test_parse_screener() -> None:
    company, vals = importers.parse_screener(screener_rows())
    assert company == "Reliance Industries"
    by = {(v.statement, v.item, v.period_end): v for v in vals}
    sales = by[("pl", "Sales", date(2024, 3, 31))]
    assert sales.value == D("899041.0") * importers.CRORE and sales.unit == "INR"
    assert by[("pl", "Net profit", date(2024, 3, 31))].value is None
    q = by[("quarters", "Sales", date(2024, 6, 30))]
    assert q.period_type == "Q"
    shares = by[("bs", "No. of Equity Shares", date(2024, 3, 31))]
    assert shares.unit == "count" and shares.value == D(6766109014)
    assert by[("bs", "Face value", date(2023, 3, 31))].value == D(10)
    assert by[("price", "PRICE:", date(2024, 3, 31))].value == D("2971.6")
    adj = by[("derived", "Adjusted Equity Shares in Cr", date(2024, 3, 31))]
    assert adj.value == D("676.6") * importers.CRORE and adj.unit == "count"
    meta = [v for v in vals if v.statement == "meta"]
    assert {m.item for m in meta} == {"Number of shares", "Market Capitalization"}


def test_parse_screener_rejects_other_sheets() -> None:
    with pytest.raises(importers.ImportError_):
        importers.parse_screener([["Sales", 1.0]])
    with pytest.raises(importers.ImportError_):
        importers.parse_screener([["COMPANY NAME", "X"]])


def test_dec_rejects_text_and_bool() -> None:
    assert importers._dec("1,234.5") == D("1234.5")
    assert importers._dec(0.1) == D("0.1")
    with pytest.raises(importers.ImportError_):
        importers._dec("abc")
    with pytest.raises(importers.ImportError_):
        importers._dec(True)


# ------------------------------------------------------------------ report
def test_report_render() -> None:
    now = datetime(2026, 12, 8, 2, 30, tzinfo=UTC)
    md = report.render(
        day=date(2026, 12, 8),
        started=now - timedelta(hours=8),
        finished=now,
        stopped="deadline",
        calls=12345,
        rows=999,
        summary=[(1, "ONE_DAY", "done", 10, 50, 999)],
        errors=[("timeout", 2)],
        sizes=[("candles_1d", 2_000_000_000)],
        coverage={"daily_done": 10, "minute_any": 0},
        planned=1,
        pending=5,
        lake={"files": 1, "rows": 3},
        inbox=[],
        notes=["n"],
    )
    assert "12,345" in md and "2.00 GB" in md and "## Next: chunk 1" in md
    assert "`timeout`: 2" in md and "no new files" in md


def test_lake_rows_exact_and_half_up_fallback() -> None:
    import polars as pl

    from retcom_market.hist.store import _lake_rows

    sch = {
        "ts": pl.Datetime("us", "UTC"),
        **{k: pl.Decimal(18, 6) for k in ("open", "high", "low", "close")},
        "volume": pl.Int64(),
    }

    def frame(px: str) -> pl.DataFrame:
        return pl.DataFrame(
            {
                "ts": [T0],
                "open": [D(px)],
                "high": [D(px)],
                "low": [D(px)],
                "close": [D(px)],
                "volume": [5],
            },
            schema=sch,
        )

    assert _lake_rows(frame("1255.25"))[0].close_p == 125525
    assert _lake_rows(frame("0.005"))[0].close_p == 1  # HALF_UP, not banker's rounding

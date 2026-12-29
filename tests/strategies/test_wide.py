"""Wide universe: only past months decide who is in; funds and unadjusted shares stay out."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from retcom_market.advisor.indicators import Bar
from retcom_market.strategies import wide
from retcom_market.strategies.templates import REGISTRY

D = Decimal
START, END = date(2024, 1, 1), date(2024, 3, 31)


def months(sid: int, turnover: dict[date, float], price: float = 10_000) -> list[wide.MonthRow]:
    return [(sid, m, t, price, 20) for m, t in turnover.items()]


def flat(first: date, n: int, t: float) -> dict[date, float]:
    return {wide.month_add(first, i): t for i in range(n)}


def test_month_add_crosses_years() -> None:
    assert wide.month_add(date(2024, 1, 1), -1) == date(2023, 12, 1)
    assert wide.month_add(date(2023, 11, 1), 3) == date(2024, 2, 1)


def test_members_use_only_earlier_months() -> None:
    old = flat(date(2023, 7, 1), 9, 100.0)
    # share 2 explodes in January 2024: it may enter in February, never in January
    hot = {**flat(date(2023, 7, 1), 6, 1.0), **flat(date(2024, 1, 1), 3, 10_000.0)}
    rows = months(1, old) + months(2, hot)
    got = wide.members_by_month(rows, set(), START, END, top_n=1)
    assert got == {START: {1}, date(2024, 2, 1): {2}, date(2024, 3, 1): {2}}


def test_funds_penny_shares_and_new_listings_stay_out() -> None:
    f = date(2023, 7, 1)
    rows = (
        months(1, flat(f, 9, 5.0))
        + months(2, flat(f, 9, 900.0))  # a fund
        + months(3, flat(f, 9, 800.0), price=500)  # 5 rupees
        + months(4, flat(date(2023, 11, 1), 5, 700.0))  # listed two months before January
        + [(5, m, 600.0, 10_000, 3) for m in flat(f, 9, 0)]  # hardly trades
    )
    got = wide.members_by_month(rows, {2}, START, END)
    assert got[START] == {1} and got[date(2024, 3, 1)] == {1}


def test_intervals_close_and_reopen() -> None:
    m = [wide.month_add(START, i) for i in range(4)]
    got = wide.intervals({m[0]: {1, 2}, m[1]: {1}, m[2]: {1, 2}, m[3]: {2}})
    assert got == {1: [(m[0], m[3])], 2: [(m[0], m[1]), (m[2], None)]}


def test_break_and_fund_names() -> None:
    t = datetime(2024, 1, 1, tzinfo=UTC)

    def bars(*px: str) -> list[Bar]:
        return [Bar(t + timedelta(days=i), D(p), D(p), D(p), D(p), 1) for i, p in enumerate(px)]

    assert wide.has_break(bars("100", "20", "21"))
    assert not wide.has_break(bars("100", "81", "97"))
    for name in ("NIFTYBEES", "LIQUIDCASE", "CPSEETF", "SETFNIF50", "MON100"):
        assert wide.FUND.search(name)
    for name in ("RELIANCE", "TCS", "GOLDIAM", "NEWGEN"):
        assert not wide.FUND.search(name)


def test_only_price_based_daily_strategies() -> None:
    ok = {k for k, x in REGISTRY.items() if wide.supports(x)}
    assert ok == {"tech_pullback", "tech_52wk_breakout", "tech_trend_hold"}

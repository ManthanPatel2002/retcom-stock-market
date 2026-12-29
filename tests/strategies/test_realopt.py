"""Option trades on real premiums: entry, settlement, gaps and planned risk."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Any

import pytest

from retcom_market.advisor.costs import Segment
from retcom_market.advisor.indicators import Bar
from retcom_market.advisor.paper import PaperInput
from retcom_market.advisor.rules import default_rules
from retcom_market.strategies import realopt, synth
from retcom_market.strategies.base import Signal
from retcom_market.strategies.engine import Dataset
from retcom_market.strategies.templates import REGISTRY

D = Decimal
SIG_DAY = date(2024, 3, 8)  # Friday after the Thursday expiry
EXP = date(2024, 3, 14)
LEGS = (("buy", "CE", 0, 1), ("sell", "CE", 4, 1))


def ist(d: date, h: int, m: int = 0) -> datetime:
    return datetime.combine(d, time(h, m), synth.IST).astimezone(UTC)


class Store:
    """Minute -> (close, volume) per (strike, kind); records which expiry was opened."""

    def __init__(self, legs: dict[tuple[int, str], dict[datetime, tuple[float, int]]]) -> None:
        self.legs, self.used = legs, set[str]()
        self.have = [date(2024, 3, 7), EXP, date(2024, 3, 21)]

    def expiries(self, und: str) -> list[date]:
        return self.have

    def leg(self, und: str, e: date, k: int, kind: str, a: datetime, b: datetime) -> Any:
        self.used.add(e.isoformat())
        return {t: x for t, x in self.legs.get((k, kind), {}).items() if a <= t <= b}


def path(last: str) -> list[Bar]:
    days = [date(2024, 3, x) for x in (11, 12, 13, 14)]
    px = [D(22_400)] * 3 + [D(last)]
    return [Bar(ist(d, 0), p, p, p, p, 0) for d, p in zip(days, px, strict=True)]


def trade(store: Store, last: str = "22700", lots: int = 50) -> Any:
    sig = Signal("NIFTY", "buy", "limit", D(22_600), D(15_000), ((D(29_000), 100),), valid_days=1,
                 holding_days_max=4, segment=Segment.OPTIONS, legs=LEGS,
                 meta={"expiry": "this_week"})  # fmt: skip
    pi = PaperInput("buy", "limit", sig.entry, sig.stop, sig.targets, 100, ist(SIG_DAY, 15, 45),
                    ist(date(2024, 3, 12), 15), "swing",
                    Segment.OPTIONS, 4, D("0.05"), "")  # fmt: skip
    real = realopt.RealOptions(store)  # type: ignore[arg-type]
    data = Dataset({}, {}, lots={"NIFTY": lots})
    t = realopt.option_trade(
        "options_weekly", sig, pi, path(last), data, real, default_rules(), SIG_DAY
    )
    return t, real.counts


MON = date(2024, 3, 11)
GOOD = {
    (22_400, "CE"): {ist(MON, 9, 16): (150.0, 10), ist(MON, 9, 18): (160.0, 10)},
    (22_600, "CE"): {ist(MON, 9, 16): (60.0, 0), ist(MON, 9, 18): (62.0, 5)},
}


def test_entry_needs_every_leg_to_trade_and_expiry_is_cash_settled() -> None:
    store = Store(GOOD)
    t, counts = trade(store)
    assert t.entry_at == ist(MON, 9, 18) and t.entry == D(98)  # 09:16 had no trade in one leg
    assert (t.exit, t.exit_reason, t.exit_at) == (D(200), "expiry", ist(EXP, 15, 30))
    assert not t.synthetic and counts == {"priced": 1} and store.used == {"2024-03-14"}
    gross = (D(200) - D(98) - D("1.11")) * 50  # half a percent of 160 + 62 on the way in
    assert t.net == (gross - t.charges).quantize(D("0.01")) and t.charges > 0
    assert t.r == pytest.approx(t.net / (98 * 50), abs=D("0.001"))  # risk = the premium paid


def test_a_losing_week_costs_about_one_r() -> None:
    t, _ = trade(Store(GOOD), last="22000")
    assert t.exit == 0 and D("-1.1") < t.r < D(-1)


def test_missing_prices_give_no_trade_and_are_counted() -> None:
    assert trade(Store({})) == (None, {"no_entry_price": 1})
    late = {k: {t + timedelta(hours=1): x for t, x in v.items()} for k, v in GOOD.items()}
    assert trade(Store(late)) == (None, {"no_entry_price": 1})
    gone = Store(GOOD)
    gone.have = [date(2024, 3, 7), date(2024, 3, 21)]
    assert trade(gone) == (None, {"no_expiry_file": 1})
    free = {**GOOD, (22_600, "CE"): {ist(MON, 9, 18): (400.0, 5)}}  # a stale quote
    assert trade(Store(free)) == (None, {"no_risk": 1})


def test_a_holiday_moves_the_expiry_earlier() -> None:
    s = Store(GOOD)
    s.have = [date(2024, 3, 7), date(2024, 3, 13), date(2024, 3, 21)]
    t, _ = trade(s)
    assert t.exit_at == ist(date(2024, 3, 13), 15, 30) and t.exit == 0  # index still at 22,400


def test_only_option_strategies_are_supported() -> None:
    ok = {k for k, x in REGISTRY.items() if realopt.supports(x)}
    assert ok == {"options_weekly", "options_intraday"}

"""Live mapping of template signals to advisor candidates/recommendations (no network, no DB)."""

from __future__ import annotations

import asyncio
import math
from datetime import UTC, date, datetime, time
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from retcom_market.advisor.costs import Segment
from retcom_market.advisor.indicators import Bar
from retcom_market.advisor.models import Candidate
from retcom_market.strategies import live
from retcom_market.strategies.base import Signal
from retcom_market.strategies.templates import OptionsIntraday, OptionsWeekly, SwingFT

D = Decimal
IST = ZoneInfo("Asia/Kolkata")
AS_OF = datetime.combine(date(2026, 12, 9), time(9, 50), IST).astimezone(UTC)  # Wednesday
EXP = date(2026, 12, 15)


def chain() -> dict[tuple[int, str], live.OptionRow]:
    out = {}
    for k in range(25000, 26201, 50):
        for kind in ("CE", "PE"):
            out[(k, kind)] = live.OptionRow(f"{k}{kind}", f"NIFTY{k}{kind}", D(k), kind, EXP, 65)
    return out


def ltp_for(spot: int) -> dict[str, Decimal]:
    """Toy smile: intrinsic + time value 120·e^(-distance/120)."""
    out = {}
    for k in range(25000, 26201, 50):
        tv = 120 * math.exp(-abs(k - spot) / 120)
        out[f"{k}CE"] = D(str(round(max(spot - k, 0) + tv, 2)))
        out[f"{k}PE"] = D(str(round(max(k - spot, 0) + tv, 2)))
    return out


def test_equity_candidate_validates() -> None:
    sig = Signal(
        "RELIANCE",
        "buy",
        "stop",
        D("1500.05"),
        D("1450"),
        ((D("1575"), 50), (D("1650"), 50)),
        3,
        10,
        Segment.DELIVERY,
        ("20-day closing breakout", "fundamental score 70/100"),
    )
    bars = [Bar(AS_OF, D(1490), D(1500), D(1480), D(1495), 1_000_000) for _ in range(40)]
    c = live.equity_candidate(SwingFT(), sig, bars, "snap-1", AS_OF, "Energy")
    m = Candidate.model_validate(c)
    assert m.timeframe.value == "swing" and m.valid_until > AS_OF
    assert m.valid_until.astimezone(IST).date() == date(2026, 12, 14)  # 3 trading days on
    rec = live.recommendation(SwingFT(), sig, c, "run-12345678", {"trend": "up"})
    assert rec.reasons.fundamental == ("fundamental score 70/100",)
    assert rec.invalidation.rule == "CLOSE_BELOW(1450)"


def test_single_long_option_premium_levels() -> None:
    sig = Signal(
        "NIFTY",
        "buy",
        "stop",
        D(25601),
        D(25480),
        ((D(25843), 100),),
        0,
        0,
        Segment.OPTIONS,
        ("range breakout",),
        legs=(("buy", "CE", 0, 1),),
    )
    c = live.option_candidate(
        OptionsIntraday(), sig, D(25590), D(14), chain(), ltp_for(25590), "s", AS_OF
    )
    m = Candidate.model_validate(c)
    assert m.instrument.strike == D(25600) and m.instrument.option_type == "CE"
    assert m.stop_loss < m.entry < m.targets[0].price and m.max_loss_per_unit == m.entry
    assert m.instrument.lot_size == 65 and not m.legs
    assert m.valid_until.astimezone(IST).time() == time(15, 0)


def test_iron_fly_is_a_credit_with_width_risk() -> None:
    legs = (("sell", "CE", 0, 1), ("sell", "PE", 0, 1), ("buy", "CE", 5, 1), ("buy", "PE", -5, 1))
    sig = Signal(
        "NIFTY",
        "buy",
        "limit",
        D(25850),
        D(17900),
        ((D(33200), 100),),
        1,
        4,
        Segment.OPTIONS,
        ("ADX 15 → range",),
        legs=legs,
    )
    c = live.option_candidate(
        OptionsWeekly(), sig, D(25600), D(13), chain(), ltp_for(25600), "s", AS_OF
    )
    m = Candidate.model_validate(c)
    lt = ltp_for(25600)
    credit = lt["25600CE"] + lt["25600PE"] - lt["25850CE"] - lt["25350PE"]
    assert m.side.value == "sell" and m.entry == live.fx.tick(credit)
    assert m.max_loss_per_unit == live.fx.tick(250 - m.entry)  # wing width − credit
    assert m.stop_loss > m.entry > m.targets[0].price and len(m.legs) == 4


def test_missing_leg_is_refused() -> None:
    sig = Signal(
        "NIFTY",
        "buy",
        "stop",
        D(27001),
        D(26900),
        ((D(27201), 100),),
        0,
        0,
        Segment.OPTIONS,
        legs=(("buy", "CE", 0, 1),),
    )
    with pytest.raises(ValueError, match="not listed"):
        live.option_candidate(
            OptionsIntraday(), sig, D(27000), D(14), chain(), ltp_for(27000), "s", AS_OF
        )


def test_adoption_needs_positive_oos_with_enough_trades() -> None:
    assert live.adoptable({"trades": 40, "expectancy_r": 0.12})
    assert not live.adoptable({"trades": 40, "expectancy_r": -0.01})
    assert not live.adoptable({"trades": 12, "expectancy_r": 0.5})
    assert not live.adoptable({"trades": 40, "expectancy_r": None})


def test_a_busy_broker_is_asked_again_and_then_left_out() -> None:
    from retcom_market.md.patient import patient
    from retcom_market.md.smartapi import SmartApiError

    slept: list[float] = []

    async def sleep(s: float) -> None:
        slept.append(s)

    def broker(fails: int, kind: str = "rate_limited") -> Any:
        left = [fails]

        async def call() -> str:
            if left[0]:
                left[0] -= 1
                raise SmartApiError(kind)
            return "ok"

        return call

    cache: dict[str, Any] = {}
    assert asyncio.run(patient(broker(2), cache, sleep)) == "ok" and slept == [10, 20]
    assert asyncio.run(patient(broker(9), {}, sleep)) is None
    n = len(slept)
    assert asyncio.run(patient(broker(1), {"waited": 475}, sleep)) is None
    assert len(slept) == n  # the scan's waiting time is used up
    with pytest.raises(SmartApiError):
        asyncio.run(patient(broker(1, "api_AB1010"), {}, sleep))

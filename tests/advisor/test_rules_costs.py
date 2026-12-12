import re
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from retcom_market.advisor.costs import Segment, quantize_inr, round_trip
from retcom_market.advisor.rules import default_rules, load_rules

D = Decimal
DAY = date(2026, 12, 7)


def test_packaged_rules_load_and_cite_sources():
    r = default_rules()
    assert r.lot_size("nifty", DAY) == 65
    # Charges are not in the advisor rules any more: one source, the simulator's dated rules.
    assert not hasattr(r, "charges")
    assert all(c.source for c in r.sim.charges)
    assert r.sim.charge_row("opt", DAY).stt_sell == D("0.0015")
    assert r.sim.charge_row("fut", DAY).stt_sell == D("0.0005")
    assert r.sim.charge_row("fut", date(2026, 3, 31)).stt_sell == D("0.0002")


def test_point_in_time_lookup_fails_before_first_rule():
    # No charge row before 2020-07-01: a backtest that early must fail, not guess today's rates.
    with pytest.raises(LookupError):
        round_trip(
            default_rules(),
            segment=Segment.DELIVERY,
            buy_value=D(100000),
            sell_value=D(100000),
            day=date(2020, 1, 1),
        )


def test_weekly_expiry_tuesday_and_holiday_moves_back(tmp_path: Path):
    r = default_rules()
    assert r.weekly_expiry("NIFTY", date(2026, 12, 7)) == date(2026, 12, 8)  # Mon -> Tue
    assert r.weekly_expiry("NIFTY", date(2026, 12, 8)) == date(2026, 12, 8)
    assert r.weekly_expiry("NIFTY", date(2026, 12, 9)) == date(2026, 12, 15)
    raw = re.sub(
        r"(?ms)^dates = \[.*?\]",
        'dates = ["2026-12-15"]',
        Path("src/retcom_market/advisor/defaults/rules.toml").read_text(),
        count=1,
    )
    p = tmp_path / "r.toml"
    p.write_text(raw)
    hol = load_rules(p)
    assert hol.weekly_expiry("NIFTY", date(2026, 12, 9)) == date(2026, 12, 14)
    assert hol.previous_trading_day(date(2026, 12, 16)) == date(2026, 12, 14)


def test_rules_reject_unknown_fields(tmp_path: Path):
    raw = Path("src/retcom_market/advisor/defaults/rules.toml").read_text()
    p = tmp_path / "r.toml"
    p.write_text(raw.replace("[sessions]", "[sessions]\nextra = 1"))
    with pytest.raises(ValidationError):
        load_rules(p)


def test_delivery_matches_knowledge_example_with_zero_brokerage():
    # knowledge/01-history-and-basics/taxes-and-costs.md: buy + sell Rs 1,00,000 with zero brokerage
    # -> STT 200, stamp 15, SEBI 0.20 ([Fact] statutory rates).
    r = default_rules()
    b = round_trip(
        r,
        segment=Segment.DELIVERY,
        buy_value=D(100000),
        sell_value=D(100000),
        day=DAY,
        broker="zero",
    )
    assert b.stt == D("200.00")
    assert b.stamp == D("15.00")
    assert b.sebi == D("0.20")
    assert b.brokerage == 0 and b.dp == 0  # "zero" broker profile: no brokerage, no DP fee
    # Exchange charge: the knowledge example uses 0.00297% ([Uncertain], "contract note is the
    # truth"); the rules file uses Angel One's published NSE rate 0.0030699% -> Rs 6.14 on
    # Rs 2,00,000. Documented in docs/TECHNICAL_DEBT.md (F-17) as a value to verify.
    assert b.exchange == D("6.14")
    assert b.gst == ((b.exchange + b.sebi) * D("0.18")).quantize(D("0.01"))


def test_delivery_with_angel_one_fees():
    # Angel One: lower of Rs 20 or 0.1% per executed order (min Rs 5); DP Rs 20 + GST on sell day.
    b = round_trip(
        default_rules(),
        segment=Segment.DELIVERY,
        buy_value=D(100000),
        sell_value=D(100000),
        day=DAY,
    )
    assert b.brokerage == D(40)
    assert b.dp == D("20.00")
    gst_on_trade = ((D(20) + D("3.07") + D("0.10")) * D("0.18")).quantize(D("0.01")) * 2
    assert b.gst == gst_on_trade + D("3.60")  # + GST on the DP charge


def test_small_equity_order_pays_the_rs5_minimum():
    # 0.1% of Rs 2,000 = Rs 2 < Rs 5 minimum -> Rs 5 per order (sim rules, Angel One page).
    b = round_trip(
        default_rules(), segment=Segment.INTRADAY, buy_value=D(2000), sell_value=D(2000), day=DAY
    )
    assert b.brokerage == D(10)


def test_option_sell_stt_example():
    # sell 1 lot of 65 at 100 premium -> STT 9.75
    b = round_trip(
        default_rules(), segment=Segment.OPTIONS, buy_value=D(0), sell_value=D(6500), day=DAY
    )
    assert quantize_inr(b.stt) == D("9.75")
    assert b.brokerage == D(20)


def test_intraday_small_trade_uses_pct_brokerage_and_zero_leg_is_free():
    b = round_trip(
        default_rules(), segment=Segment.INTRADAY, buy_value=D(10000), sell_value=D(0), day=DAY
    )
    assert b.brokerage == D("10.000")  # 0.1% < Rs 20
    assert b.stt == 0


def test_negative_values_rejected():
    with pytest.raises(ValueError):
        round_trip(
            default_rules(), segment=Segment.FUTURES, buy_value=D(-1), sell_value=D(0), day=DAY
        )


def test_rounded_output_is_strings_with_total():
    b = round_trip(
        default_rules(),
        segment=Segment.FUTURES,
        buy_value=D(1625000),
        sell_value=D(1625000),
        day=DAY,
    )
    out = b.rounded()
    assert out["stt"] == "812.50"
    assert Decimal(out["total"]) == quantize_inr(b.total)

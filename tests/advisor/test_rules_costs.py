import re
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from retcom_market.advisor.costs import Segment, quantize_inr, round_trip
from retcom_market.advisor.rules import RuleNotFoundError, default_rules, load_rules

D = Decimal
DAY = date(2026, 12, 7)


def test_packaged_rules_load_and_cite_sources():
    r = default_rules()
    assert r.lot_size("nifty", DAY) == 65
    assert all(c.source.startswith("knowledge/") for c in r.charges)
    assert r.charges_on(DAY).stt_options_sell_premium == D("0.0015")


def test_point_in_time_lookup_fails_before_first_rule():
    with pytest.raises(RuleNotFoundError):
        default_rules().charges_on(date(2020, 1, 1))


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
    # knowledge taxes-and-costs: buy+sell 1,00,000, zero brokerage -> STT 200, stamp 15, ~238 total
    r = default_rules()
    b = round_trip(r, segment=Segment.DELIVERY, buy_value=D(100000), sell_value=D(100000), day=DAY)
    assert b.stt == D("200.000")
    assert quantize_inr(b.stamp) == D("15.00")
    assert quantize_inr(b.sebi) == D("0.20")
    assert quantize_inr(b.exchange) == D("5.94")
    # upstox profile adds 2 x Rs 20 brokerage (conservative), DP 20 + GST
    assert b.brokerage == D(40)
    assert quantize_inr(b.dp) == D("23.60")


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

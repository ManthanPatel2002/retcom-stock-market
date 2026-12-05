from datetime import UTC, datetime, timedelta
from decimal import Decimal

from retcom_market.advisor import indicators as ind
from retcom_market.advisor import regime as rg

D = Decimal
T0 = datetime(2025, 1, 1, tzinfo=UTC)


def series(closes):
    return [ind.Bar(T0 + timedelta(days=i), c, c + 1, c - 1, c, 1) for i, c in enumerate(closes)]


def test_trend_up_down_unknown():
    up = series([D(1000 + i) for i in range(260)])
    assert rg.classify_trend(up)[0] == "up"
    down = series([D(2000 - i) for i in range(260)])
    assert rg.classify_trend(down)[0] == "down"
    assert rg.classify_trend(up[:100]) == ("unknown", None)


def test_vol_buckets():
    hist = [D(12 + (i % 10)) for i in range(252)]
    assert rg.classify_vol([*hist, D(26)])[0] == "stress"
    assert rg.classify_vol([*hist, D(11)])[0] == "low"
    assert rg.classify_vol(hist[:10])[0] == "unknown"


def test_breadth_buckets_and_minimum_names():
    assert rg.classify_breadth(D(70)) == "healthy"
    assert rg.classify_breadth(D(10)) == "washed_out"
    assert rg.classify_breadth(None) == "unknown"
    few = [series([D(100 + i) for i in range(210)])] * 10
    assert rg.breadth_pct(few) is None
    many = [series([D(100 + i) for i in range(210)])] * 60
    assert rg.breadth_pct(many) == D(100)


def test_allowed_styles_framework_table():
    calm_up = rg.Regime("up", True, "normal", "healthy", "neutral", D(13), D(40), D(65))
    a = rg.allowed_styles(calm_up)
    assert a["long_breakout"] == "full" and a["short"] == "no"
    weak = rg.Regime("up", True, "normal", "weak", "neutral", D(13), D(40), D(30))
    assert rg.allowed_styles(weak)["long_breakout"] == "caution"
    stress = rg.Regime("down", True, "stress", "weak", "neutral", D(30), D(99), D(20))
    s = rg.allowed_styles(stress)
    assert s["option_sell_defined"] == "no" and s["long_term_add"] == "full"


def test_unknown_trend_takes_most_restrictive():
    unk = rg.Regime("unknown", None, "unknown", "unknown", "unknown", None, None, None)
    a = rg.allowed_styles(unk)
    assert a["long_breakout"] == "no" and a["short"] == "no" and a["long_term_add"] == "full"
    assert rg.fit_value("caution") == D("0.5")

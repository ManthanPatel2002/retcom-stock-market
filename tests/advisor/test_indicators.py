from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from retcom_market.advisor import indicators as ind

D = Decimal
T0 = datetime(2026, 1, 1, tzinfo=UTC)


def bars(closes: list[str], spread: str = "1") -> list[ind.Bar]:
    s = D(spread)
    return [
        ind.Bar(T0 + timedelta(days=i), D(c), D(c) + s, D(c) - s, D(c), 1000)
        for i, c in enumerate(closes)
    ]


def test_sma_and_alignment():
    assert ind.sma([D(1), D(2), D(3), D(4)], 2) == [None, D("1.5"), D("2.5"), D("3.5")]
    assert ind.sma([D(1)], 3) == [None]


def test_ema_seed_and_step():
    out = ind.ema([D(1), D(2), D(3), D(4)], 3)
    assert out[:2] == [None, None]
    assert out[2] == D(2)
    assert out[3] == D(3)  # 4*0.5 + 2*0.5


def test_rsi_extremes():
    up = [D(i) for i in range(1, 30)]
    assert ind.rsi(up, 14)[-1] == D(100)
    flat = [D(10)] * 20
    assert ind.rsi(flat, 14)[-1] == D(50)
    down = [D(100 - i) for i in range(30)]
    assert ind.rsi(down, 14)[-1] == D(0)


def test_rsi_known_value():
    # alternating +1/-1 -> avg gain == avg loss -> 50
    closes = [D(10 + (i % 2)) for i in range(40)]
    assert abs(ind.rsi(closes, 14)[-1] - D(50)) < D("4")


def test_atr_constant_range():
    b = bars(["100"] * 20, spread="2")
    assert ind.atr(b, 14)[-1] == D(4)
    assert ind.atr(b, 14)[12] is None


def test_true_range_uses_gap():
    b = [
        ind.Bar(T0, D(100), D(101), D(99), D(100), 1),
        ind.Bar(T0 + timedelta(days=1), D(110), D(111), D(109), D(110), 1),
    ]
    assert ind.true_range(b)[1] == D(11)


def test_adx_strong_trend_high_flat_low():
    trend = bars([str(100 + 2 * i) for i in range(60)])
    assert ind.adx(trend, 14)[-1] > D(50)
    chop = bars([str(100 + (i % 2)) for i in range(60)], spread="1")
    assert ind.adx(chop, 14)[-1] < D(30)


def test_macd_signal_exists_after_warmup():
    closes = [D(100 + i) for i in range(60)]
    line, sig = ind.macd(closes)
    assert line[24] is None and line[25] is not None
    assert sig[33] is not None and sig[32] is None


def test_vwap_weighted():
    b = [
        ind.Bar(T0, D(10), D(10), D(10), D(10), 100),
        ind.Bar(T0 + timedelta(minutes=1), D(20), D(20), D(20), D(20), 300),
    ]
    assert ind.vwap(b) == [D(10), D("17.5")]


def test_highest_lowest_pct():
    v = [D(1), D(3), D(2), D(5)]
    assert ind.highest(v, 2) == [None, D(3), D(3), D(5)]
    assert ind.lowest(v, 3) == [None, None, D(1), D(2)]
    assert ind.pct_change(v, 1)[1] == D(200)


@pytest.mark.parametrize(
    "o,h,l,c",
    [("10", "9", "8", "9"), ("0", "1", "0", "1"), ("10", "12", "11", "10")],
)
def test_bar_validation(o, h, l, c):  # noqa: E741
    with pytest.raises(ValueError):
        ind.Bar(T0, D(o), D(h), D(l), D(c), 1)


def test_bar_requires_tz_and_period_positive():
    with pytest.raises(ValueError):
        ind.Bar(datetime(2026, 1, 1), D(1), D(1), D(1), D(1), 1)
    with pytest.raises(ValueError):
        ind.sma([D(1)], 0)

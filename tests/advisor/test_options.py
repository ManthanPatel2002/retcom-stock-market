from decimal import Decimal

import pytest

from retcom_market.advisor import options as op

D = Decimal


def q(bid, ask, oi=1000, vol=500, chg=0):
    return op.Quote(D(bid), D(ask), oi, chg, vol, D(15))


def chain():
    rows = []
    for k, (cb, ca, coi), (pb, pa, poi) in [
        (24800, ("260", "262", 500), ("40", "40.5", 3000)),
        (24900, ("190", "192", 800), ("70", "71", 2500)),
        (25000, ("130", "131", 2000), ("110", "111", 2000)),
        (25100, ("80", "81", 3000), ("160", "162", 900)),
        (25200, ("45", "45.5", 4000), ("225", "228", 400)),
    ]:
        rows.append(op.Strike(D(k), q(cb, ca, coi), q(pb, pa, poi)))
    return op.Chain("NIFTY", D(25010), 65, tuple(rows))


def test_pcr_and_band():
    c = chain()
    assert op.pcr_oi(c) == D(8800) / D(10300)
    assert op.pcr_oi(c, D("0.5")) == D(5400) / D(5800)  # 24885..25135 -> 24900,25000,25100


def test_max_pain_and_walls():
    c = chain()
    assert op.max_pain(c) == D(25000)
    w = op.oi_walls(c, top=1)
    assert w == {"call_oi_resistance": [D(25200)], "put_oi_support": [D(24800)]}


def test_iv_rank_example_from_knowledge():
    hist = [D(10)] * 10 + [D(30)] + [D(12)] * 9 + [D(20)] * 10  # min 10, max 30
    rank, _pct = op.iv_rank(hist, D(16))
    assert rank == D(30)
    assert op.iv_rank(hist[:5], D(16)) == (None, None)


def test_liquidity_filter():
    assert op.is_liquid(q("100", "101"), is_index=True)
    assert not op.is_liquid(q("100", "104"), is_index=True)  # ~3.9% spread
    assert op.is_liquid(q("100", "104"), is_index=False)
    assert not op.is_liquid(q("100", "101", oi=10), is_index=True)
    assert not op.is_liquid(q("0", "1"), is_index=True)


def test_bull_and_bear_spreads_conservative_fills():
    c = chain()
    bull = op.debit_spread(c, "bull")
    assert bull is not None and bull.net_debit == D(131) - D(45)
    assert bull.max_profit == D(200) - D(86) and bull.breakeven == D(25086)
    bear = op.debit_spread(c, "bear")
    assert bear is not None and bear.net_debit == D(111) - D(40)
    assert op.debit_spread(c, "bull", width_steps=5) is None


def test_spread_rejected_when_a_leg_is_illiquid():
    c = chain()
    wide = op.Strike(D(24800), q("260", "262", 500), q("40", "41", 3000))  # 2.5% spread
    c2 = op.Chain("NIFTY", c.spot, 65, (wide, *c.strikes[1:]))
    assert op.debit_spread(c2, "bear") is None


def test_chain_validation():
    with pytest.raises(ValueError):
        op.Chain("X", D(0), 1, ())
    s = op.Strike(D(1), q("1", "2"), q("1", "2"))
    with pytest.raises(ValueError):
        op.Chain("X", D(1), 1, (s, s))

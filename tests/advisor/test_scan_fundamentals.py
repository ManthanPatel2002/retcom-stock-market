from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from retcom_market.advisor import scan
from retcom_market.advisor.data.manual_import import FundamentalRow
from retcom_market.advisor.fundamentals import scorecard
from retcom_market.advisor.indicators import Bar
from retcom_market.advisor.models import Candidate

D = Decimal
T0 = datetime(2025, 9, 1, 10, 0, tzinfo=UTC)
AS_OF = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)


FOUR = D(4)
NINETY = D(90)


def mk(closes, vols=None, rng=FOUR):
    vols = vols or [200000] * len(closes)
    out = []
    for i, c in enumerate(closes):
        o = c
        out.append(Bar(T0 + timedelta(days=i), o, max(o, c) + rng, min(o, c) - rng, c, vols[i]))
    return out


def ctx(bars, rs=NINETY):
    return scan.ScanContext("ABC", "it", bars, rs, "snap-1", AS_OF)


def test_breakout_s2_produces_valid_candidate():
    closes = [D(500) + D(i) / 2 for i in range(299)] + [D(652)]
    vols = [200000] * 299 + [600000]
    cands, _ = scan.swing(ctx(mk(closes, vols)))
    s2 = [c for c in cands if c["strategy_id"] == "swing_s2_breakout"]
    assert s2, "expected S2 breakout"
    c = Candidate.model_validate(s2[0])
    assert c.stop_loss < c.entry < c.targets[0].price < c.targets[1].price
    assert c.reward_risk == D("2.5")  # 50% at 2R + 50% at 3R (ticks may round by a paisa)


def test_filters_reject_illiquid_low_rs_short_history():
    closes = [D(500) + D(i) for i in range(300)]
    assert scan.swing(ctx(mk(closes, [10] * 300)))[1][0].reason == "adv_below_10cr"
    assert scan.swing(ctx(mk(closes), rs=D(50)))[1][0].reason == "rs_rank_below_70"
    assert scan.swing(ctx(mk(closes[:100])))[1][0].reason == "history_lt_260_bars"


def test_rs_ranks_and_tick():
    r = scan.rs_ranks({"a": D(10), "b": D(20), "c": None})
    assert r == {"a": D(50), "b": D(100), "c": None}
    assert scan.tick(D("101.03")) == D("101.05")


def fund(**over):
    base = dict(
        symbol="ABC",
        sector="it",
        period_end=date(2026, 9, 30),
        filed_on=date(2026, 10, 20),
        revenue_cr=D(1000),
        ebit_cr=D(250),
        pat_cr=D(180),
        cfo_cr=D(200),
        total_debt_cr=D(100),
        equity_cr=D(900),
        interest_cr=D(10),
        shares_cr=D(10),
        promoter_pct=D(55),
        pledge_pct=D(0),
        auditor_qualified=False,
        price=D(400),
        revenue_3y_ago_cr=D(650),
        eps_3y_ago=D(11),
    )
    base.update(over)
    return FundamentalRow(**base)


def test_scorecard_quality_company_and_red_flags():
    s = scorecard(fund(), date(2026, 12, 7))
    assert s.red_flags == () and not s.stale and s.total >= 15
    assert s.ratios["roce_pct"] == "25.00" and s.ratios["pe"] == "22.22"
    bad = scorecard(fund(pledge_pct=D(40), cfo_cr=D(50), auditor_qualified=True), date(2027, 6, 1))
    assert set(bad.red_flags) == {"PLEDGE_GT_25PCT", "CFO_PAT_LT_0_5", "AUDITOR_QUALIFIED"}
    assert bad.stale


def test_long_term_needs_fundamentals_and_trend():
    closes = [D(300) + D(i) / 3 for i in range(300)]
    bars = mk(closes)
    assert scan.long_term(ctx(bars), None, ())[1][0].reason == "no_fundamentals_imported"
    assert scan.long_term(ctx(bars), 20, ("PLEDGE_GT_25PCT",))[1][0].reason.startswith("red_flags")
    cands, rej = scan.long_term(ctx(bars), 20, ())
    assert not rej and Candidate.model_validate(cands[0]).timeframe.value == "long_term"

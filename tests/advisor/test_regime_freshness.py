"""Milestone C, P-7: every recommendation names the regime it was judged on, and that regime is
the run's own (or a checked, named other run's), fresh for the timeframe, never future-dated."""

from datetime import UTC, datetime, timedelta

import pytest

from retcom_market.advisor import db, store
from retcom_market.advisor.models import Timeframe

from .test_store_pipeline import CFG, NOW, R, rec

ALLOWED = {"long_breakout": "full", "mean_reversion_long": "full"}
GOOD = {"trend": "up", "vol": "normal", "vix": "13", "allowed_styles": ALLOWED}


@pytest.fixture
def s(tmp_path):
    with store.session_scope(f"sqlite:///{tmp_path / 't.db'}") as sess:
        yield sess


def regime(s, rid, as_of=NOW, payload=None):
    return store.save_snapshot(
        s, kind="regime", source="t", as_of=as_of, run_id=rid, payload=payload or GOOD
    )


def run(s, with_regime=True, **kw):
    rid = store.new_run(s, "eod", NOW)
    if with_regime:
        regime(s, rid, **kw)
    store.save_snapshot(
        s, kind="news_check", source="t", as_of=NOW, run_id=rid, payload={"event_mode": "normal"}
    )
    bars = store.save_snapshot(
        s, kind="universe_bars", source="t", as_of=NOW, run_id=rid, payload={"x": 1}
    )
    return rid, bars


def stored(s, out):
    return s.get(db.Recommendation, out["id"]).record


def prov(s, out):
    return stored(s, out)["computed"]


def test_same_run_regime_is_used_and_recorded(s):
    rid, sid = run(s)
    out = store.submit(s, rec(rid, sid), CFG, R, NOW)
    p = prov(s, out)["regime_provenance"]
    assert p["source"] == "same_run" and p["run_id"] == rid
    assert p["age_s"] == 0 and p["max_age_hours"] == 96 and p["checksum"]
    assert prov(s, out)["regime_snapshot"] == p["snapshot_id"]


def test_missing_regime_is_refused_not_treated_as_neutral(s):
    rid, sid = run(s, with_regime=False)
    with pytest.raises(store.SubmitError, match="no regime snapshot"):
        store.submit(s, rec(rid, sid), CFG, R, NOW)


def test_regime_without_market_data_is_missing_not_neutral(s):
    blank = {"trend": "unknown", "vol": "unknown", "allowed_styles": ALLOWED}
    rid, sid = run(s, payload=blank)
    with pytest.raises(store.SubmitError, match="missing, not neutral"):
        store.submit(s, rec(rid, sid), CFG, R, NOW)


def test_a_neutral_regime_is_a_real_classification(s):
    neutral = {"trend": "range", "vol": "normal", "vix": "14", "allowed_styles": ALLOWED}
    rid, sid = run(s, payload=neutral)
    assert store.submit(s, rec(rid, sid), CFG, R, NOW)["accepted"]


def test_incomplete_regime_is_refused(s):
    rid, sid = run(s, payload={"trend": "up"})
    with pytest.raises(store.SubmitError, match="incomplete"):
        store.submit(s, rec(rid, sid), CFG, R, NOW)


def test_stale_regime_is_refused_per_timeframe(s):
    rid, sid = run(s, as_of=NOW - timedelta(hours=97))
    with pytest.raises(store.SubmitError, match="older than 96 h for swing"):
        store.submit(s, rec(rid, sid), CFG, R, NOW)


def test_future_dated_regime_is_refused(s):
    rid, sid = run(s, as_of=NOW + timedelta(hours=1))
    with pytest.raises(store.SubmitError, match="future"):
        store.submit(s, rec(rid, sid), CFG, R, NOW)


def test_other_run_regime_is_used_only_when_fresh_and_is_named(s):
    other = store.new_run(s, "premarket", NOW)
    regime(s, other, as_of=NOW - timedelta(hours=2))
    rid, sid = run(s, with_regime=False)
    out = store.submit(s, rec(rid, sid), CFG, R, NOW)
    p = prov(s, out)["regime_provenance"]
    assert p["source"] == "other_run" and p["run_id"] == other and p["age_s"] == 7200


def test_stale_other_run_regime_is_refused(s):
    other = store.new_run(s, "premarket", NOW)
    regime(s, other, as_of=NOW - timedelta(days=5))
    rid, sid = run(s, with_regime=False)
    with pytest.raises(store.SubmitError, match=r"\(other_run\) is older"):
        store.submit(s, rec(rid, sid), CFG, R, NOW)


def test_a_run_never_borrows_when_its_own_regime_fails(s):
    rid, sid = run(s, as_of=NOW - timedelta(hours=100))  # own snapshot: stale
    later = store.new_run(s, "eod", NOW)
    regime(s, later)  # another run has a fresh one
    with pytest.raises(store.SubmitError, match=r"\(same_run\) is older"):
        store.submit(s, rec(rid, sid), CFG, R, NOW)


def test_intraday_needs_todays_session():
    snap = db.Snapshot(
        id="r",
        run_id="x",
        kind="regime",
        source="t",
        as_of=datetime(2026, 12, 7, 3, 0, tzinfo=UTC),  # 08:30 IST
        available_at=NOW,
        payload=GOOD,
        checksum="c",
    )
    close = datetime(2026, 12, 7, 9, 55, tzinfo=UTC)  # 15:25 IST, same session
    assert store.regime_problem(snap, Timeframe.INTRADAY, close, CFG) is None
    snap.as_of = datetime(2026, 12, 6, 17, 30, tzinfo=UTC)  # 23:00 IST the day before
    why = store.regime_problem(
        snap, Timeframe.INTRADAY, datetime(2026, 12, 6, 23, 30, tzinfo=UTC), CFG
    )
    assert why == "is from another session (intraday needs today's regime)"
    assert store.regime_problem(snap, Timeframe.SWING, close, CFG) is None


def test_risk_sizing_uses_the_vix_of_the_chosen_regime(s):
    # a newer, unrelated snapshot with a stress VIX must not change this run's sizing
    rid, sid = run(s)
    other = store.new_run(s, "eod", NOW)
    regime(s, other, payload={**GOOD, "vix": "40"})
    calm = store.submit(s, rec(rid, sid), CFG, R, NOW)
    assert prov(s, calm)["regime_provenance"]["run_id"] == rid
    assert "VIX_HALF_SIZE" not in str(stored(s, calm))
    rid2, sid2 = run(s, payload={**GOOD, "vix": "40"})
    hot = store.submit(
        s,
        rec(
            rid2,
            sid2,
            instrument={
                "exchange": "NSE",
                "symbol": "XYZ",
                "segment": "delivery",
                "sector": "fmcg",
            },
        ),
        CFG,
        R,
        NOW,
    )
    assert "VIX_HALF_SIZE" in str(stored(s, hot))

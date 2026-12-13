from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal as D

import pytest
from pydantic import ValidationError

from retcom_market.advisor.models import AgentView, Bias, Timeframe
from retcom_market.specialists import levels
from retcom_market.specialists.contract import (
    Calculation,
    Fact,
    Level,
    SpecialistResult,
    empty,
)

from .helpers import bars

T = datetime(2026, 12, 13, tzinfo=UTC)
FACT = Fact(key="close", label="Close", value=D(100), source="snap:1")


def ok(**kw: object) -> SpecialistResult:
    base: dict[str, object] = {
        "agent": "technical-trader",
        "status": "ok",
        "instrument": "X",
        "started_at": T,
        "finished_at": T,
    }
    return SpecialistResult.model_validate({**base, **kw})


def view(bias: Bias, snaps: tuple[str, ...] = ()) -> AgentView:
    return AgentView(
        instrument="X", bias=bias, strength=D("0.5"), horizon=Timeframe.SWING, snapshot_ids=snaps
    )


def test_failed_results_carry_no_analysis_and_need_a_code() -> None:
    r = empty("news-trader", "X", "timeout", T, T, error_code="timeout")
    assert r.status == "timeout" and not r.facts
    with pytest.raises(ValidationError, match="carries no analysis"):
        ok(status="failed", error_code="internal_error", facts=[FACT])
    with pytest.raises(ValidationError, match="needs an error_code"):
        ok(status="failed")
    with pytest.raises(ValidationError, match="error_code is only"):
        ok(error_code="timeout")


def test_directional_view_needs_backing_snapshots() -> None:
    assert ok(facts=[FACT], view=view(Bias.BULL, ("snap:1",))).view is not None
    with pytest.raises(ValidationError, match="directional view"):
        ok(facts=[FACT], view=view(Bias.BULL))
    with pytest.raises(ValidationError, match="directional view"):
        ok(facts=[FACT], view=view(Bias.BEAR, ("snap:other",)))
    ok(view=view(Bias.NEUTRAL))  # neutral needs nothing


def test_levels_must_come_from_calculations() -> None:
    calc = Calculation(id="stop_atr", formula="close - 2 * atr14", value=D(95))
    ok(calculations=[calc], levels=[Level(kind="stop", price=D(95), basis="stop_atr")])
    with pytest.raises(ValidationError, match="not a calculation"):
        ok(levels=[Level(kind="stop", price=D(95), basis="invented")])
    with pytest.raises(ValidationError, match="duplicate"):
        ok(calculations=[calc, calc])


def test_partial_and_insufficient_rules() -> None:
    with pytest.raises(ValidationError, match="missing_data"):
        ok(status="partial")
    with pytest.raises(ValidationError, match="insufficient_data allows"):
        ok(
            status="insufficient_data",
            missing_data=["x"],
            facts=[FACT],
            view=view(Bias.BULL, ("snap:1",)),
        )
    with pytest.raises(ValidationError, match="finished_at"):
        ok(finished_at=T - timedelta(seconds=1))
    with pytest.raises(ValidationError):
        ok(ranking_score=D("1.5"))
    with pytest.raises(ValidationError):
        ok(unknown_field=1)
    with pytest.raises(ValidationError):
        ok(agent="made-up-agent")


def test_swing_points_have_no_look_ahead() -> None:
    bs = bars(60)
    highs, lows = levels.swing_points(bs, 3)
    assert highs and lows
    assert max(highs + lows) <= len(bs) - 1 - 3  # the last k bars are never swing points
    for i in highs:
        assert bs[i].high == max(b.high for b in bs[i - 3 : i + 4])
    # adding a future bar cannot change already-confirmed points
    h2, l2 = levels.swing_points(bars(61), 3)
    assert set(highs) <= set(h2) and set(lows) <= set(l2)


def test_nearest_levels_and_stops() -> None:
    bs = bars(120, drift=0.0)
    close = bs[-1].close
    sup = levels.nearest_support(bs, 3, 120)
    res = levels.nearest_resistance(bs, 3, 120)
    assert sup is not None and sup < close
    assert res is not None and res > close
    assert levels.to_tick(D("100.03"), D("0.05"), up=False) == D("100.00")
    assert levels.to_tick(D("100.01"), D("0.05"), up=True) == D("100.05")
    assert levels.atr_stop(D(100), D(2), D(2), D("0.05")) == D("96.00")
    assert levels.structure_stop(D(95), D(2), D("0.1"), D("0.05")) == D("94.80")
    assert levels.structure_stop(D(95), D("0.1"), D("0.1"), D("0.05")) == D("94.95")  # 1-tick floor
    assert levels.r_targets(D(100), D(96), [D("1.5"), D(3)], D("0.05")) == [D(106), D(112)]
    assert levels.r_targets(D(100), D(101), [D(2)], D("0.05")) == []
    with pytest.raises(ValueError):
        levels.swing_points(bs, 0)

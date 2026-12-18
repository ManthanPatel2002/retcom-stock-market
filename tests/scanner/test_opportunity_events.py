"""Contract ``opportunity-event.v1``: the golden fixture validates and round-trips exactly, the
frontend copy is byte-identical, and bad events are refused."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from retcom_market.scanner.events import OpportunityEventV1, build, safe_build

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = ROOT / "tests" / "contracts" / "opportunity_event.v1.json"
FE_COPY = (
    ROOT.parent
    / "frontend"
    / "src"
    / "lib"
    / "__tests__"
    / "fixtures"
    / "opportunity_event.v1.json"
)


def test_golden_fixture_round_trips() -> None:
    for raw in json.loads(GOLDEN.read_text()):
        ev = OpportunityEventV1.model_validate(raw)
        out = ev.model_dump(mode="json", exclude_none=True)
        assert out == {k: v for k, v in raw.items() if v is not None}


def test_frontend_copy_is_identical() -> None:
    if not FE_COPY.exists():
        pytest.skip("frontend checkout not next to stock-market")
    assert FE_COPY.read_bytes() == GOLDEN.read_bytes()


@pytest.mark.parametrize(
    "bad",
    [
        {"to_state": "bought"},
        {"side": "BUY"},
        {"symbol": "INFY; rm"},
        {"entry": "1e3"},
        {"extra": 1},
        {"strategy_version": 0},
    ],
)
def test_bad_events_are_refused(bad: dict[str, object]) -> None:
    base = json.loads(GOLDEN.read_text())[1]
    base.pop("at")
    with pytest.raises(ValidationError):
        build({**base, **bad})
    assert (
        safe_build(
            {**base, **bad}, OpportunityEventV1.model_validate(json.loads(GOLDEN.read_text())[1]).at
        )
        is None
    )

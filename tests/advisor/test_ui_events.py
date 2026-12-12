"""Contract ``ui-event.v1`` (advisor/notify.py::UiEventV1): every real publisher sends a valid
event, a bad event is dropped (never breaks the pipeline), and the golden fixture is the one the
frontend parses (byte-identical copy in frontend/src/lib/__tests__/fixtures/)."""

import json
import os
from datetime import timedelta
from pathlib import Path

import pytest
from pydantic import ValidationError

from retcom_market.advisor import notify, store

from .test_store_pipeline import CFG, NOW, R, _approved, leader, rec, setup_run

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = ROOT / "tests" / "contracts" / "ui_event.v1.json"
FRONTEND_COPY = (
    ROOT.parent / "frontend" / "src" / "lib" / "__tests__" / "fixtures" / "ui_event.v1.json"
)


class Bus:
    def __init__(self):
        self.sent = []

    def publish(self, channel, body):
        self.sent.append((channel, json.loads(body)))


@pytest.fixture
def bus(monkeypatch):
    b = Bus()
    monkeypatch.setattr(notify, "_client", lambda: b)
    return b


@pytest.fixture
def s(tmp_path):
    with store.session_scope(f"sqlite:///{tmp_path / 't.db'}") as sess:
        yield sess


def _events(s, bus):
    rid, _, sid = setup_run(s)
    _approved(s)
    # published to the leader book: rec_proposed
    store.submit(s, rec(rid, sid), CFG, R, NOW, leader(), source="agents.consensus")
    far = rec(rid, sid, stop_loss="400")  # stop far outside the ATR band: risk veto
    store.submit(s, far, CFG, R, NOW)
    store.finish_run(s, rid)
    return bus.sent


def test_every_real_publisher_sends_a_valid_event(s, bus):
    sent = _events(s, bus)
    kinds = [b["kind"] for _, b in sent]
    assert kinds == ["run_running", "rec_proposed", "veto", "run_ok"]
    for ch, body in sent:
        assert ch in (notify.AGENT, notify.RECS)
        assert notify.UiEventV1.model_validate(body).schema_version == "ui-event.v1"


def test_a_bad_event_is_dropped_not_raised(bus):
    assert notify.publish(notify.AGENT, {"type": "order", "kind": "x"}) is False
    assert notify.publish(notify.AGENT, {"type": "run", "kind": "run_ok", "extra": 1}) is False
    assert bus.sent == []
    with pytest.raises(ValidationError):
        notify.event({"type": "rec", "kind": "rec_proposed", "side": "buy"})


def test_long_text_is_cut_not_refused(bus):
    assert notify.publish(notify.AGENT, {"type": "veto", "kind": "veto", "text": "x" * 500})
    assert len(bus.sent[0][1]["text"]) == 200


def _normalized(sent):
    out = []
    for i, (ch, body) in enumerate(sent):
        b = dict(body)
        b["at"] = (NOW + timedelta(seconds=i)).isoformat()
        if "run_id" in b:
            b["run_id"] = "run-0001"
        if "rec_id" in b:
            b["rec_id"] = "rec-0001"
        out.append({"ch": ch, "data": b})
    return out


def test_golden_fixture_matches_the_real_events(s, bus):
    got = json.dumps(_normalized(_events(s, bus)), indent=2, sort_keys=True) + "\n"
    if os.environ.get("UPDATE_CONTRACTS") == "1":
        GOLDEN.parent.mkdir(exist_ok=True)
        GOLDEN.write_text(got)
    assert GOLDEN.read_text() == got, "contract changed: UPDATE_CONTRACTS=1 and copy to frontend"


def test_golden_fixture_is_mirrored_in_the_frontend():
    if not FRONTEND_COPY.parent.parent.parent.is_dir():
        pytest.skip("frontend repo is not checked out next to stock-market (workspace-only check)")
    assert FRONTEND_COPY.read_text() == GOLDEN.read_text(), "copy tests/contracts to frontend"

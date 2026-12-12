"""Contract paper-event.v1 (sim/events.py): every event the paper engine emits in real scenarios
passes; malformed events fail; the golden fixture is what the backend and frontend test against
(byte-identical copy in frontend/src/lib/__tests__/fixtures/)."""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError
from sim_helpers import at

from retcom_market.sim import events
from retcom_market.sim.engine import AccountLimits, Engine, Event, OrderRequest
from retcom_market.sim.types import OrderType, Product, Side

D = Decimal
ROOT = Path(__file__).resolve().parents[2]
GOLDEN = ROOT / "tests" / "contracts" / "paper_event.v1.json"
FRONTEND_COPY = (
    ROOT.parent / "frontend" / "src" / "lib" / "__tests__" / "fixtures" / "paper_event.v1.json"
)
Feed = Callable[..., None]


def req(side: Side = Side.BUY, qty: int = 10, **kw: object) -> OrderRequest:
    return OrderRequest("A", "2885", side, qty, **kw)  # type: ignore[arg-type]


def scenario(eng: Engine, feed: Feed) -> list[Event]:
    """Order + fill + GTT trigger, a resting order cancelled, then a daily-loss breach."""
    evs = eng.drain_events()
    feed("2885", "1000", at(10, 0), "999.95", "1000.05")
    eng.place(req(qty=10, product=Product.CNC), at(10, 0))
    sell = req(side=Side.SELL, qty=10, product=Product.CNC)
    eng.create_gtt("A", "2885", [(D("1050"), sell)], at(10, 1), at(10, 1) + timedelta(days=365))
    feed("2885", "1050.5", at(10, 3), "1050.45", "1050.55")
    rest = eng.place(req(qty=5, order_type=OrderType.LIMIT, price=D("1000")), at(10, 4))
    eng.cancel(rest.id, at(10, 4))
    eng.limits["A"] = AccountLimits(daily_loss_limit=D("100"))
    feed("2885", "1000", at(10, 5), "999.95", "1000.05")
    eng.place(req(qty=100), at(10, 5))  # long 100 MIS, then the price drops
    feed("2885", "900.5", at(10, 6), "900.45", "900.55")
    eng.on_time(at(10, 6))
    return evs + eng.drain_events()


def test_every_emitted_event_meets_the_contract(eng: Engine, feed: Feed) -> None:
    evs = scenario(eng, feed)
    kinds = {e.kind for e in evs}
    assert {"order", "fill", "gtt", "alert", "ledger"} <= kinds
    for e in evs:
        body = json.loads(events.to_wire(e))
        assert body["schema_version"] == "paper-event.v1" and body["kind"] == e.kind
        assert set(body) == {"schema_version", "kind", "ts", "account_id", "data"}


def golden(evs: list[Event]) -> str:
    first: dict[str, dict[str, object]] = {}
    for e in evs:
        first.setdefault(e.kind, json.loads(events.to_wire(e)))
    return json.dumps([first[k] for k in sorted(first)], indent=2, sort_keys=True) + "\n"


def test_golden_fixture_matches_the_engine(eng: Engine, feed: Feed) -> None:
    got = golden(scenario(eng, feed))
    if os.environ.get("UPDATE_CONTRACTS") == "1":
        GOLDEN.write_text(got)
    assert GOLDEN.read_text() == got, "contract changed: UPDATE_CONTRACTS=1 and copy to frontend"


def test_golden_fixture_is_mirrored_in_the_frontend() -> None:
    if not FRONTEND_COPY.parent.is_dir():
        pytest.skip("frontend repo is not checked out next to stock-market (workspace-only check)")
    assert FRONTEND_COPY.read_text() == GOLDEN.read_text(), "copy tests/contracts to frontend"


NOW = datetime(2026, 12, 11, 4, 0, tzinfo=UTC)
GOOD = Event("gtt", NOW, "A", {"id": "G1", "status": "TRIGGERED"})


@pytest.mark.parametrize(
    "bad",
    [
        Event("teleport", NOW, "A", {}),  # unknown kind
        Event("fill", NOW, "A", {"id": "F1"}),  # core keys missing
        Event("ledger", NOW, "A", {"note": "x"}),  # neither cash nor kind+amount
        Event("gtt", datetime(2026, 12, 11, 4, 0), "A", {"id": "G1", "status": "x"}),  # naive ts
        Event("gtt", NOW, "", {"id": "G1", "status": "x"}),  # no account
        Event("alert", NOW, "A", {"type": "x", "loss": Decimal("1")}),  # not JSON data
    ],
)
def test_malformed_events_are_rejected(bad: Event) -> None:
    with pytest.raises(ValidationError):
        events.to_wire(bad)


def test_additive_data_keys_are_compatible_and_top_level_keys_are_not() -> None:
    extra = Event("gtt", NOW, "A", {"id": "G1", "status": "TRIGGERED", "new_field": 1})
    assert json.loads(events.to_wire(extra))["data"]["new_field"] == 1
    with pytest.raises(ValidationError):
        events.PaperEventV1.model_validate({**json.loads(events.to_wire(GOOD)), "surprise": True})

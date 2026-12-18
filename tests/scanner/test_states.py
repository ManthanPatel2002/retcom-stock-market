"""Opportunity state machine: allowed moves, scan observations, recommendation following."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from retcom_market.scanner import states as st

D = Decimal
DAY = date(2026, 12, 17)


def scan(state: str, kind: str, **kw: object) -> st.Move | None:
    args: dict[str, object] = {
        "last_seen_day": DAY, "stop": None, "side": "buy", "valid_until": None,
        "bar_days_absent": 0,
    }  # fmt: skip
    args.update(kw)
    close = args.pop("close", None)
    return st.on_scan(state, st.Seen(kind, DAY, close), **args)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("a", "b", "ok"),
    [
        ("forming", "confirmed", True),
        ("watchlist", "confirmed", True),
        ("confirmed", "forming", False),  # never backwards
        ("paper_entered", "paper_eligible", False),
        ("confirmed", "expired", True),
        ("exit_signal", "invalidated", False),  # terminal stays terminal
        ("invalidated", "forming", False),
    ],
)
def test_allowed(a: str, b: str, ok: bool) -> None:
    assert st.allowed(a, b) is ok  # type: ignore[arg-type]


def test_forming_confirms_and_never_goes_back() -> None:
    assert scan("forming", "confirmed") == st.Move("confirmed", "trigger fired")
    assert scan("confirmed", "forming") is None
    assert scan("forming", "forming") is None


def test_absent_forming_gets_a_grace_period() -> None:
    assert scan("forming", "absent", bar_days_absent=st.FORMING_GRACE_DAYS) is None
    m = scan("forming", "absent", bar_days_absent=st.FORMING_GRACE_DAYS + 1)
    assert m is not None and m.to == "invalidated"


def test_confirmed_is_invalidated_by_a_close_beyond_the_stop() -> None:
    assert scan("confirmed", "absent", stop=D(95), close=D("95.5")) is None
    m = scan("confirmed", "absent", stop=D(95), close=D(95))
    assert m is not None and m.to == "invalidated"
    m = scan("confirmed", "confirmed", stop=D(105), side="sell", close=D(106))
    assert m is not None and m.to == "invalidated"


def test_confirmed_expires_after_validity() -> None:
    assert scan("confirmed", "absent", valid_until=DAY) is None
    m = scan("confirmed", "absent", valid_until=date(2026, 12, 16))
    assert m is not None and m.to == "expired"


def test_rec_following() -> None:
    assert st.on_rec("confirmed", None) is None
    assert st.on_rec("confirmed", "proposed") == st.Move(
        "paper_eligible", "rec published after risk checks and consensus"
    )
    m = st.on_rec("paper_eligible", "open")
    assert m is not None and m.to == "paper_entered"
    assert st.on_rec("paper_entered", "partial") is None
    m = st.on_rec("paper_entered", "stopped")
    assert m is not None and m.to == "exit_signal"
    assert st.on_rec("exit_signal", "closed") is None

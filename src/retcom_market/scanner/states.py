"""Opportunity state machine (docs/architecture/target-architecture.md §Opportunity states).

    research_idea → watchlist → forming → confirmed → paper_eligible → paper_entered → exit_signal
                                     ↘ invalidated / expired (from any non-terminal state)

The scanner only observes ``forming`` / ``confirmed`` / ``absent`` and prices; the recommendation
pipeline (specialists → consensus → ``store.submit``) decides ``paper_eligible`` by publishing a
rec, and the paper tracker moves it to ``paper_entered`` / ``exit_signal``. Nothing here trades.

Grace and expiry are [Strategy] defaults: a forming setup missing for more than
``FORMING_GRACE_DAYS`` bar days is invalidated; a confirmed one with no published rec is expired
after its signal's ``valid_days``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Literal

State = Literal[
    "research_idea",
    "watchlist",
    "forming",
    "confirmed",
    "paper_eligible",
    "paper_entered",
    "exit_signal",
    "invalidated",
    "expired",
]
TERMINAL: frozenset[State] = frozenset({"exit_signal", "invalidated", "expired"})
ORDER: tuple[State, ...] = (
    "research_idea",
    "watchlist",
    "forming",
    "confirmed",
    "paper_eligible",
    "paper_entered",
    "exit_signal",
)
FORMING_GRACE_DAYS = 2
REC_ENTERED = frozenset({"open", "partial"})
REC_DONE = frozenset({"closed", "stopped", "expired", "invalidated"})


def allowed(a: State, b: State) -> bool:
    """Forward along ORDER (skipping allowed), or to invalidated/expired; never out of a
    terminal state and never backwards."""
    if a in TERMINAL:
        return False
    if b in ("invalidated", "expired"):
        return True
    return b in ORDER and ORDER.index(b) > ORDER.index(a)


@dataclass(frozen=True)
class Seen:
    """What one scan saw for one (strategy version, symbol, side)."""

    kind: Literal["forming", "confirmed", "absent"]
    bar_day: date
    close: Decimal | None = None  # last close, for the stop check


@dataclass(frozen=True)
class Move:
    to: State
    reason: str


def on_scan(
    state: State,
    seen: Seen,
    *,
    last_seen_day: date,
    stop: Decimal | None,
    side: str,
    valid_until: date | None,
    bar_days_absent: int,
) -> Move | None:
    """The transition a scan causes, or None (stay). ``bar_days_absent`` = bar days since
    ``last_seen_day`` (from the trading calendar), used only when ``seen.kind == "absent"``."""
    if state in TERMINAL:
        return None
    if seen.kind == "confirmed" and ORDER.index(state) < ORDER.index("confirmed"):
        return Move("confirmed", "trigger fired")
    if state == "confirmed":
        if stop is not None and seen.close is not None:
            broken = seen.close <= stop if side == "buy" else seen.close >= stop
            if broken:
                return Move("invalidated", "close beyond the stop before any entry")
        if valid_until is not None and seen.bar_day > valid_until:
            return Move("expired", "signal validity ended without a published rec")
        return None
    if seen.kind == "absent" and state == "forming" and bar_days_absent > FORMING_GRACE_DAYS:
        return Move("invalidated", f"setup not seen for {bar_days_absent} bar days")
    if seen.kind == "forming" and ORDER.index(state) < ORDER.index("forming"):
        return Move("forming", "filters pass; trigger pending")
    return None


def on_rec(state: State, rec_status: str | None) -> Move | None:
    """Follow the linked recommendation (``advisor.recommendations.status``)."""
    if state in TERMINAL or rec_status is None:
        return None
    if rec_status in REC_DONE:
        return Move("exit_signal", f"rec {rec_status}")
    if rec_status in REC_ENTERED and state != "paper_entered":
        return Move("paper_entered", "paper position open")
    if rec_status == "proposed" and ORDER.index(state) < ORDER.index("paper_eligible"):
        return Move("paper_eligible", "rec published after risk checks and consensus")
    return None

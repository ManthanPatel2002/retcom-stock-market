"""Trading mode guard: this project is paper-trading only (``TRADING_MODE=paper``).

There is no live-order code anywhere. This module makes the mode explicit: every long-running
entry point (CLIs, the job worker, the backend through its own settings) calls
:func:`require_paper` first, and any value other than ``paper`` refuses to start. A missing
variable means ``paper``. Live trading is not a supported value; adding one needs a separately
approved, explicitly scoped change.
"""

from __future__ import annotations

import os
from typing import Final, Literal

PAPER: Final = "paper"
TradingMode = Literal["paper"]


class TradingModeError(RuntimeError):
    """``TRADING_MODE`` is set to something other than ``paper``."""


def trading_mode(env: dict[str, str] | None = None) -> TradingMode:
    raw = (os.environ if env is None else env).get("TRADING_MODE", PAPER)
    value = raw.strip().lower()
    if value != PAPER:
        # The value itself is not echoed: env values are never logged.
        raise TradingModeError("TRADING_MODE must be 'paper' (the only supported mode)")
    return PAPER


def require_paper(env: dict[str, str] | None = None) -> None:
    """Fail closed at start-up unless the mode is paper."""
    trading_mode(env)

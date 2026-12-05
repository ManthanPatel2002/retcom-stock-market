from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from decimal import Decimal

import pytest
from sim_helpers import at, instruments, quote

from retcom_market.sim.engine import Engine
from retcom_market.sim.rules import SimRules, load_rules


@pytest.fixture
def rules() -> SimRules:
    return load_rules()


@pytest.fixture
def eng(rules: SimRules) -> Engine:
    e = Engine(rules)
    for i in instruments():
        e.add_instrument(i)
    e.open_account("A", Decimal("500000"), at(9, 0))
    return e


@pytest.fixture
def feed(eng: Engine) -> Callable[..., None]:
    def _f(
        token: str,
        ltp: str,
        ts: datetime,
        bid: str | None = None,
        ask: str | None = None,
        **kw: object,
    ) -> None:
        eng.on_quote(quote(token, ltp, ts, bid, ask, **kw), ts)

    return _f

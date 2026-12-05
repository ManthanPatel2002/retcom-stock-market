from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest

from retcom_market.advisor.models import Candidate

NOW = datetime(2026, 12, 7, 4, 0, tzinfo=UTC)
TODAY = date(2026, 12, 7)


def cand(**over: Any) -> Candidate:
    base: dict[str, Any] = {
        "strategy_id": "swing_breakout",
        "timeframe": "swing",
        "instrument": {"exchange": "NSE", "symbol": "ABC", "segment": "delivery", "sector": "it"},
        "side": "buy",
        "entry_type": "stop",
        "entry": "480",
        "stop_loss": "461.10",
        "targets": [{"price": "518", "pct_qty": 50}, {"price": "537", "pct_qty": 50}],
        "valid_until": NOW + timedelta(days=3),
        "atr": "12",
        "holding_days_max": 20,
        "snapshot_ids": ["snap1"],
        "as_of": NOW,
    }
    base.update(over)
    return Candidate.model_validate(base)


@pytest.fixture
def make_cand():
    return cand


@pytest.fixture
def d():
    return Decimal

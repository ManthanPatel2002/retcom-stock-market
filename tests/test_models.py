from datetime import UTC, datetime
from decimal import Decimal

import pytest

from retcom_market import Exchange, Quote

NOW = datetime(2026, 12, 4, 9, 30, tzinfo=UTC)


def make(**kw):
    base = {
        "symbol": "TCS",
        "exchange": Exchange.NSE,
        "price": Decimal("100.00"),
        "currency": "INR",
        "as_of": NOW,
    }
    return Quote(**(base | kw))


def test_valid_quote():
    assert make().price == Decimal("100.00")


def test_zero_price_allowed():
    assert make(price=Decimal(0)).price == 0


def test_negative_price_rejected():
    with pytest.raises(ValueError):
        make(price=Decimal("-0.01"))


def test_float_price_rejected():
    with pytest.raises(TypeError):
        make(price=100.0)


@pytest.mark.parametrize("cur", ["inr", "IN", "INRR", "1NR"])
def test_bad_currency_rejected(cur):
    with pytest.raises(ValueError):
        make(currency=cur)


def test_naive_datetime_rejected():
    with pytest.raises(ValueError):
        make(as_of=datetime(2026, 12, 4, 9, 30))

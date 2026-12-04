from datetime import UTC, datetime
from decimal import Decimal

import pandas as pd
import pytest

from retcom_market import Exchange, MarketDataError, QuoteNotFoundError
from retcom_market.providers.yahoo import YahooQuoteProvider, float_to_price, to_yahoo_ticker


class FakeTicker:
    def __init__(self, frame, currency="INR"):
        self._frame = frame
        self.history_metadata = {"currency": currency}

    def history(self, **_):
        return self._frame


def frame(close):
    idx = pd.DatetimeIndex([pd.Timestamp("2026-12-04 15:29", tz="Asia/Kolkata")])
    return pd.DataFrame({"Close": [close]}, index=idx)


def test_ticker_suffix():
    assert to_yahoo_ticker(" tcs ", Exchange.NSE) == "TCS.NS"
    assert to_yahoo_ticker("TCS", Exchange.BSE) == "TCS.BO"


@pytest.mark.parametrize(
    ("value", "expected"),
    [(1234.050048828125, "1234.05"), (0.005, "0.01"), (0.0, "0.00"), (99.994999, "99.99")],
)
def test_float_to_price_rounding(value, expected):
    assert float_to_price(value) == Decimal(expected)


def test_get_quote_converts_to_utc_decimal():
    seen = {}

    def factory(t):
        seen["ticker"] = t
        return FakeTicker(frame(3456.789))

    q = YahooQuoteProvider(factory).get_quote("tcs", Exchange.NSE)
    assert seen["ticker"] == "TCS.NS"
    assert q.symbol == "TCS"
    assert q.price == Decimal("3456.79")
    assert q.currency == "INR"
    assert q.as_of == datetime(2026, 12, 4, 9, 59, tzinfo=UTC)


def test_get_quote_empty_raises():
    provider = YahooQuoteProvider(lambda t: FakeTicker(pd.DataFrame()))
    with pytest.raises(QuoteNotFoundError):
        provider.get_quote("NOPE", Exchange.NSE)


def test_get_quote_provider_failure_wrapped():
    class Broken(FakeTicker):
        def history(self, **_):
            raise ConnectionError("offline")

    provider = YahooQuoteProvider(lambda t: Broken(None))
    with pytest.raises(MarketDataError):
        provider.get_quote("TCS", Exchange.NSE)

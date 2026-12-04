"""Yahoo Finance provider (free, unofficial, ~15 min delayed). Swap for a broker API later."""

from datetime import UTC
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from retcom_market.errors import MarketDataError, QuoteNotFoundError
from retcom_market.models import Exchange, Quote

_SUFFIX = {Exchange.NSE: ".NS", Exchange.BSE: ".BO"}
PRICE_STEP = Decimal("0.01")


def to_yahoo_ticker(symbol: str, exchange: Exchange) -> str:
    return f"{symbol.strip().upper()}{_SUFFIX[exchange]}"


def float_to_price(value: float) -> Decimal:
    """Convert a provider float to Decimal at the input boundary (via str, then 2 dp HALF_UP)."""
    return Decimal(str(value)).quantize(PRICE_STEP, rounding=ROUND_HALF_UP)


class YahooQuoteProvider:
    def __init__(self, ticker_factory: Any = None) -> None:
        if ticker_factory is None:
            import yfinance

            ticker_factory = yfinance.Ticker
        self._ticker_factory = ticker_factory

    def get_quote(self, symbol: str, exchange: Exchange) -> Quote:
        ticker = self._ticker_factory(to_yahoo_ticker(symbol, exchange))
        try:
            history = ticker.history(period="5d", interval="1m")
        except Exception as exc:  # network / provider failures
            raise MarketDataError(f"provider error for {symbol}: {exc}") from exc
        if history is None or history.empty:
            raise QuoteNotFoundError(f"no data for {symbol} on {exchange}")
        last_time = history.index[-1].to_pydatetime().astimezone(UTC)
        last_close = float(history["Close"].iloc[-1])
        currency = (ticker.history_metadata or {}).get("currency") or "INR"
        return Quote(
            symbol=symbol.strip().upper(),
            exchange=exchange,
            price=float_to_price(last_close),
            currency=currency.upper(),
            as_of=last_time,
        )

class MarketDataError(Exception):
    """Base error for market data problems."""


class QuoteNotFoundError(MarketDataError):
    """No price data available for the requested symbol."""

from typing import Protocol

from retcom_market.models import Exchange, Quote


class QuoteProvider(Protocol):
    def get_quote(self, symbol: str, exchange: Exchange) -> Quote: ...

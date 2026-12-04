"""Core market data models. Money is always Decimal + ISO 4217 currency code."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum


class Exchange(StrEnum):
    NSE = "NSE"
    BSE = "BSE"


@dataclass(frozen=True, slots=True)
class Quote:
    symbol: str
    exchange: Exchange
    price: Decimal
    currency: str
    as_of: datetime  # timezone-aware, UTC

    def __post_init__(self) -> None:
        if not isinstance(self.price, Decimal):
            raise TypeError("price must be Decimal")
        if self.price < 0:
            raise ValueError("price must not be negative")
        if len(self.currency) != 3 or not self.currency.isalpha() or not self.currency.isupper():
            raise ValueError(f"invalid ISO 4217 currency code: {self.currency!r}")
        if self.as_of.tzinfo is None or self.as_of.utcoffset() is None:
            raise ValueError("as_of must be timezone-aware")

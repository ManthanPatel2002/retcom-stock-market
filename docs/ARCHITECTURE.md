# Architecture
- `models.py` — `Quote` (Decimal price + ISO currency + UTC time), `Exchange` (NSE/BSE).
- `providers/` — `QuoteProvider` protocol; `YahooQuoteProvider` (float → Decimal via str, 2 dp HALF_UP at input).
- `errors.py` — `MarketDataError`, `QuoteNotFoundError`.
- Used by the backend as a library (`pip install -e ../stock-market`).
- Next: indicators, strategy signals (intraday / swing / long-term).

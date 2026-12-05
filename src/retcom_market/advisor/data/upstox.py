"""Upstox read-only market-data client (approved broker API; free with an account + API key).

Endpoints used ([verify] against https://upstox.com/developer/api-documentation):
- GET /v2/option/chain?instrument_key=<key>&expiry_date=YYYY-MM-DD  (chain + Greeks)
- GET /v2/market-quote/ltp?instrument_key=<k1,k2>                    (last price)
This module never calls order endpoints (and the workspace hook blocks them). The access token
comes from env (UPSTOX_ACCESS_TOKEN); it is never logged or written to snapshots.
Only known fields are picked from responses and then validated strictly.
"""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from typing import Any

import httpx

from retcom_market.advisor import options as op

BASE = "https://api.upstox.com"
INDEX_KEYS = {"NIFTY": "NSE_INDEX|Nifty 50", "BANKNIFTY": "NSE_INDEX|Nifty Bank"}
MAX_BYTES = 4 * 1024 * 1024


class BrokerDataError(RuntimeError):
    """Short, log-safe code; never contains the token or full URL."""


def _dec(v: Any, *, allow_zero: bool = True) -> Decimal:
    if isinstance(v, bool) or not isinstance(v, int | float | str):
        raise BrokerDataError("bad_number")
    d = Decimal(str(v))
    if not d.is_finite() or d < 0 or (d == 0 and not allow_zero):
        raise BrokerDataError("bad_number")
    return d


def _int(v: Any) -> int:
    d = _dec(v)
    return int(d)


def _quote(side: dict[str, Any], lot: int) -> op.Quote:
    md = side.get("market_data") or {}
    gk = side.get("option_greeks") or {}
    oi_units = _int(md.get("oi", 0))
    prev = _int(md.get("prev_oi", 0))
    iv_raw = gk.get("iv")
    return op.Quote(
        bid=_dec(md.get("bid_price", 0)),
        ask=_dec(md.get("ask_price", 0)),
        oi=oi_units // lot,
        oi_change=(oi_units - prev) // lot,
        volume=_int(md.get("volume", 0)) // lot,
        iv=_dec(iv_raw) if iv_raw not in (None, "") else None,
    )


def parse_chain(payload: dict[str, Any], underlying: str, lot: int) -> op.Chain:
    if payload.get("status") != "success" or not isinstance(payload.get("data"), list):
        raise BrokerDataError("bad_status")
    rows = payload["data"]
    if not rows:
        raise BrokerDataError("empty_chain")
    spot = _dec(rows[0].get("underlying_spot_price"), allow_zero=False)
    strikes = []
    for r in rows:
        if not isinstance(r, dict):
            raise BrokerDataError("bad_row")
        strikes.append(
            op.Strike(
                _dec(r.get("strike_price"), allow_zero=False),
                _quote(r.get("call_options") or {}, lot),
                _quote(r.get("put_options") or {}, lot),
            )
        )
    strikes.sort(key=lambda s: s.strike)
    return op.Chain(underlying, spot, lot, tuple(strikes), is_index=underlying in INDEX_KEYS)


class UpstoxClient:
    def __init__(self, token: str, client: httpx.Client | None = None) -> None:
        if not token:
            raise BrokerDataError("no_token")
        self._c = client or httpx.Client(timeout=httpx.Timeout(10.0))
        self._h = {"Authorization": f"Bearer {token}", "Accept": "application/json"}

    def _get(self, path: str, params: dict[str, str]) -> dict[str, Any]:
        try:
            r = self._c.get(BASE + path, params=params, headers=self._h)
        except httpx.TimeoutException as exc:
            raise BrokerDataError("timeout") from exc
        except httpx.HTTPError as exc:
            raise BrokerDataError("network") from exc
        if r.status_code == 401:
            raise BrokerDataError("token_expired_or_invalid")
        if r.status_code == 429:
            raise BrokerDataError("rate_limited")
        if r.status_code != 200:
            raise BrokerDataError(f"http_{r.status_code}")
        if len(r.content) > MAX_BYTES:
            raise BrokerDataError("too_large")
        try:
            data = json.loads(r.content)
        except json.JSONDecodeError as exc:
            raise BrokerDataError("bad_json") from exc
        if not isinstance(data, dict):
            raise BrokerDataError("bad_json")
        return data

    def option_chain(self, underlying: str, expiry: date, lot: int) -> op.Chain:
        key = INDEX_KEYS.get(underlying.upper())
        if key is None:
            raise BrokerDataError("unknown_underlying")
        data = self._get(
            "/v2/option/chain", {"instrument_key": key, "expiry_date": expiry.isoformat()}
        )
        return parse_chain(data, underlying.upper(), lot)

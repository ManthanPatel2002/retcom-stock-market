"""Angel One SmartAPI REST client (read-only: auth, profile, candles, OI, quotes, margin, greeks).

- Our own client (not the SDK) so we control headers, rate limits, timeouts and Decimal parsing.
- JSON numbers are parsed straight to ``Decimal`` (never float).
- Session: TOTP login; refresh on token errors; one retry. Tokens live in memory only.
- Errors carry a short code, never a secret or a full response body.
Endpoints and limits: backend/docs/paper-trading/SMARTAPI-NOTES.md.
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Callable
from datetime import datetime
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

import httpx
import pyotp
from pydantic import BaseModel, ConfigDict, Field

from retcom_market.md.candles import Candle
from retcom_market.md.ratelimit import Limiter, MemoryLimiter
from retcom_market.md.settings import MdSettings

IST = ZoneInfo("Asia/Kolkata")
UTC = ZoneInfo("UTC")

P_LOGIN = "/rest/auth/angelbroking/user/v1/loginByPassword"
P_TOKEN = "/rest/auth/angelbroking/jwt/v1/generateTokens"  # noqa: S105 - URL path
P_PROFILE = "/rest/secure/angelbroking/user/v1/getProfile"
P_LOGOUT = "/rest/secure/angelbroking/user/v1/logout"
P_CANDLES = "/rest/secure/angelbroking/historical/v1/getCandleData"
P_OI = "/rest/secure/angelbroking/historical/v1/getOIData"
P_QUOTE = "/rest/secure/angelbroking/market/v1/quote/"
P_MARGIN = "/rest/secure/angelbroking/margin/v1/batch"
P_GREEKS = "/rest/secure/angelbroking/marketData/v1/optionGreek"
P_NSE_INTRADAY = "/rest/secure/angelbroking/marketData/v1/nseIntraday"
P_CAUTION = "/rest/secure/angelbroking/securities/v1/cautionaryScrips"
# Read-only portfolio route (verified from angel-one/smartapi-python _routes["api.holding"], GET).
P_HOLDING = "/rest/secure/angelbroking/portfolio/v1/getHolding"

TOKEN_ERRORS = {"AG8001", "AG8002", "AG8003", "AB1010", "AB8050", "AB8051"}
MAX_BODY = 50 * 1024 * 1024  # instrument master is large; API responses are small
log = logging.getLogger(__name__)

INTERVALS = (
    "ONE_MINUTE",
    "THREE_MINUTE",
    "FIVE_MINUTE",
    "TEN_MINUTE",
    "FIFTEEN_MINUTE",
    "THIRTY_MINUTE",
    "ONE_HOUR",
    "ONE_DAY",
)
HIST_EXCHANGES = ("NSE", "NFO", "BSE", "BFO", "MCX")


class SmartApiError(Exception):
    """``kind`` is log-safe: http_<status>, api_<errorcode>, rate_limited, timeout, bad_response."""

    def __init__(self, kind: str) -> None:
        super().__init__(kind)
        self.kind = kind


class _Lenient(BaseModel):
    # Adapter edge: Angel may add fields; we keep only what we model.
    model_config = ConfigDict(extra="ignore", frozen=True)


class SessionTokens(_Lenient):
    jwtToken: str = Field(min_length=10)
    refreshToken: str = Field(min_length=10)
    feedToken: str = Field(min_length=10)


class DepthLevel(_Lenient):
    price: Decimal = Field(ge=0)
    quantity: int = Field(ge=0)
    orders: int = Field(ge=0, default=0)


class Depth(_Lenient):
    buy: list[DepthLevel] = []
    sell: list[DepthLevel] = []


class FullQuote(_Lenient):
    exchange: str
    tradingSymbol: str = ""
    symbolToken: str
    ltp: Decimal = Field(ge=0)
    open: Decimal | None = None
    high: Decimal | None = None
    low: Decimal | None = None
    close: Decimal | None = None
    tradeVolume: int | None = None
    opnInterest: int | None = None
    upperCircuit: Decimal | None = None
    lowerCircuit: Decimal | None = None
    exchFeedTime: str | None = None
    depth: Depth | None = None


def _num(x: Any) -> Decimal:
    if isinstance(x, Decimal):
        return x
    if isinstance(x, int | str):
        return Decimal(x)
    raise SmartApiError("bad_response")


MAX_BAD_SHARE = 0.05  # more bad rows than this in one response = untrustworthy data, fail loudly


def parse_candles(rows: Any) -> list[Candle]:
    """``[[ts, o, h, l, c, v], ...]`` -> validated candles (UTC).

    A malformed response raises. Rows with impossible OHLC/volume (seen around NSE special
    sessions, e.g. 2 Mar 2024) are dropped and counted; if more than ``MAX_BAD_SHARE`` of the rows
    are bad the whole response is rejected (``bad_candle``) rather than silently thinned.
    """
    if rows is None:
        return []
    if not isinstance(rows, list):
        raise SmartApiError("bad_response")
    out: list[Candle] = []
    bad = 0
    for r in rows:
        if not isinstance(r, list) or len(r) < 6:
            raise SmartApiError("bad_response")
        ts = datetime.fromisoformat(str(r[0]))
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=IST)
        o, h, lo, c = (_num(v) for v in r[1:5])
        vol = int(_num(r[5]))
        if min(o, h, lo, c) < 0 or h < max(o, c, lo) or lo > min(o, c) or vol < 0:
            bad += 1
            continue
        out.append(Candle(ts.astimezone(UTC), o, h, lo, c, vol))
    if bad:
        if bad > MAX_BAD_SHARE * len(rows):
            raise SmartApiError("bad_candle")
        log.warning("dropped %d invalid candle row(s) of %d", bad, len(rows))
    return out


def fmt_ist(dt: datetime) -> str:
    return dt.astimezone(IST).strftime("%Y-%m-%d %H:%M")


class SmartApiClient:
    def __init__(
        self,
        settings: MdSettings,
        *,
        limiter: Limiter | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
        totp_now: Callable[[str], str] | None = None,
        timeout_s: float = 15.0,
    ) -> None:
        if not settings.has_angel_credentials():
            raise SmartApiError("missing_credentials")
        self._s = settings
        self._limiter = limiter or MemoryLimiter()
        self._http = httpx.AsyncClient(
            base_url=settings.angel_base_url,
            timeout=httpx.Timeout(timeout_s),
            transport=transport,
            follow_redirects=False,
        )
        self._totp_now = totp_now or (lambda secret: pyotp.TOTP(secret).now())
        self._tokens: SessionTokens | None = None
        self._login_lock = asyncio.Lock()

    # ------------------------------------------------------------------ plumbing
    def _headers(self, auth: bool) -> dict[str, str]:
        key = self._s.angel_api_key
        assert key is not None  # noqa: S101 - checked in __init__
        h = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "X-UserType": "USER",
            "X-SourceID": "WEB",
            "X-ClientLocalIP": self._s.angel_client_local_ip,
            "X-ClientPublicIP": self._s.angel_client_public_ip,
            "X-MACAddress": self._s.angel_mac_address,
            "X-PrivateKey": key.get_secret_value(),
        }
        if auth and self._tokens is not None:
            h["Authorization"] = f"Bearer {self._tokens.jwtToken}"
        return h

    @property
    def feed_token(self) -> str | None:
        return self._tokens.feedToken if self._tokens else None

    @property
    def jwt(self) -> str | None:
        return self._tokens.jwtToken if self._tokens else None

    def _secret(self, v: Any) -> str:
        if v is None:
            raise SmartApiError("missing_credentials")
        return str(v.get_secret_value())

    async def _raw(self, method: str, path: str, limit_key: str, body: Any, auth: bool) -> Any:
        await self._limiter.acquire(limit_key)
        try:
            resp = await self._http.request(
                method,
                path,
                headers=self._headers(auth),
                content=json.dumps(body) if body is not None else None,
            )
        except httpx.TimeoutException as e:
            raise SmartApiError("timeout") from e
        except httpx.HTTPError as e:
            raise SmartApiError("network") from e
        if len(resp.content) > MAX_BODY:
            raise SmartApiError("too_large")
        if resp.status_code == 403 and b"rate" in resp.content.lower():
            raise SmartApiError("rate_limited")
        if resp.status_code in (401, 403):
            raise SmartApiError("auth")
        if resp.status_code >= 400:
            raise SmartApiError(f"http_{resp.status_code}")
        try:
            env = json.loads(resp.content, parse_float=Decimal)
        except ValueError as e:
            raise SmartApiError("bad_response") from e
        if not isinstance(env, dict):
            raise SmartApiError("bad_response")
        ok = env.get("status", env.get("success"))
        if ok is not True:
            code = str(env.get("errorcode") or env.get("errorCode") or "unknown")
            raise SmartApiError("auth" if code in TOKEN_ERRORS else f"api_{code}")
        return env.get("data")

    async def _call(self, method: str, path: str, limit_key: str, body: Any = None) -> Any:
        """Authenticated call with one session refresh and rate-limit backoff."""
        if self._tokens is None:
            await self.login()
        backoff = 1.0
        refreshed = False
        for _ in range(5):
            try:
                return await self._raw(method, path, limit_key, body, auth=True)
            except SmartApiError as e:
                if e.kind == "rate_limited":
                    await asyncio.sleep(backoff)
                    backoff = min(backoff * 2, 30)
                    continue
                if e.kind == "auth" and not refreshed:
                    refreshed = True
                    await self.refresh()
                    continue
                raise
        raise SmartApiError("rate_limited")

    # ------------------------------------------------------------------ session
    async def login(self) -> None:
        async with self._login_lock:
            body = {
                "clientcode": self._secret(self._s.angel_client_code),
                "password": self._secret(self._s.angel_pin),
                "totp": self._totp_now(self._secret(self._s.angel_totp_secret)),
            }
            data = await self._raw("POST", P_LOGIN, "login", body, auth=False)
            self._tokens = SessionTokens.model_validate(data)

    async def refresh(self) -> None:
        if self._tokens is None:
            await self.login()
            return
        try:
            data = await self._raw(
                "POST", P_TOKEN, "token", {"refreshToken": self._tokens.refreshToken}, auth=True
            )
            self._tokens = SessionTokens.model_validate(data)
        except SmartApiError:
            self._tokens = None
            await self.login()

    async def logout(self) -> None:
        if self._tokens is None:
            return
        try:
            await self._raw(
                "POST",
                P_LOGOUT,
                "misc",
                {"clientcode": self._secret(self._s.angel_client_code)},
                auth=True,
            )
        finally:
            self._tokens = None

    async def close(self) -> None:
        await self._http.aclose()

    async def profile(self) -> dict[str, Any]:
        data = await self._call("GET", P_PROFILE, "profile")
        if not isinstance(data, dict):
            raise SmartApiError("bad_response")
        # Keep only non-PII capability fields.
        return {k: data.get(k) for k in ("exchanges", "products") if k in data}

    async def holdings(self) -> list[dict[str, Any]]:
        """Read-only demat holdings (GET). Raw rows; parse with ``md.holdings.summarize``."""
        data = await self._call("GET", P_HOLDING, "profile")
        if data is None:
            return []
        if not isinstance(data, list):
            raise SmartApiError("bad_response")
        return [x for x in data if isinstance(x, dict)]

    # ------------------------------------------------------------------ data
    async def candles(
        self, exchange: str, token: str, interval: str, start: datetime, end: datetime
    ) -> list[Candle]:
        if exchange not in HIST_EXCHANGES:
            raise SmartApiError("unsupported_exchange")
        if interval not in INTERVALS:
            raise SmartApiError("bad_interval")
        if start >= end:
            raise SmartApiError("bad_range")
        body = {
            "exchange": exchange,
            "symboltoken": token,
            "interval": interval,
            "fromdate": fmt_ist(start),
            "todate": fmt_ist(end),
        }
        return parse_candles(await self._call("POST", P_CANDLES, "candles", body))

    async def oi_history(
        self, exchange: str, token: str, interval: str, start: datetime, end: datetime
    ) -> list[tuple[datetime, int]]:
        body = {
            "exchange": exchange,
            "symboltoken": token,
            "interval": interval,
            "fromdate": fmt_ist(start),
            "todate": fmt_ist(end),
        }
        data = await self._call("POST", P_OI, "oi", body) or []
        out = []
        for r in data:
            ts = datetime.fromisoformat(str(r["time"]))
            oi = int(_num(r["oi"]))
            if oi < 0:
                raise SmartApiError("bad_response")
            out.append((ts.astimezone(UTC), oi))
        return out

    async def quotes(self, mode: str, exchange_tokens: dict[str, list[str]]) -> list[FullQuote]:
        if mode not in ("LTP", "OHLC", "FULL"):
            raise SmartApiError("bad_mode")
        if sum(len(v) for v in exchange_tokens.values()) > 50:
            raise SmartApiError("too_many_tokens")
        data = await self._call(
            "POST", P_QUOTE, "quote", {"mode": mode, "exchangeTokens": exchange_tokens}
        )
        fetched = (data or {}).get("fetched", [])
        return [FullQuote.model_validate(q) for q in fetched]

    async def margin(self, positions: list[dict[str, Any]]) -> dict[str, Any]:
        if not 0 < len(positions) <= 50:
            raise SmartApiError("bad_positions")
        data = await self._call("POST", P_MARGIN, "margin", {"positions": positions})
        if not isinstance(data, dict):
            raise SmartApiError("bad_response")
        return data

    async def option_greeks(self, underlying: str, expiry: str) -> list[dict[str, Any]]:
        data = await self._call(
            "POST", P_GREEKS, "greeks", {"name": underlying, "expirydate": expiry}
        )
        return list(data or [])

    async def nse_intraday(self) -> dict[str, Decimal]:
        data = await self._call("GET", P_NSE_INTRADAY, "misc") or []
        return {str(r["SymbolName"]): _num(r["Multiplier"]) for r in data}

    async def cautionary(self) -> dict[str, str]:
        data = await self._call("POST", P_CAUTION, "misc", {"scripconsent": "yes"}) or []
        return {str(r["token"]): str(r["message"])[:300] for r in data}

    async def scrip_master(self) -> list[dict[str, Any]]:
        """Daily instrument dump (no auth). Large (tens of MB)."""
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(120.0)) as c:
                r = await c.get(self._s.angel_scrip_master_url)
        except httpx.HTTPError as e:
            raise SmartApiError("network") from e
        if r.status_code != 200:
            raise SmartApiError(f"http_{r.status_code}")
        if len(r.content) > 200 * 1024 * 1024:
            raise SmartApiError("too_large")
        rows = json.loads(r.content)
        if not isinstance(rows, list):
            raise SmartApiError("bad_response")
        return rows

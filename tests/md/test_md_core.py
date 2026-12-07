from __future__ import annotations

import asyncio
import json
from datetime import UTC, date, datetime
from decimal import Decimal

import httpx
import pytest
from pydantic import SecretStr

from retcom_market.md.instruments import build_universe, parse_row
from retcom_market.md.ratelimit import Budget, MemoryLimiter, RedisLimiter
from retcom_market.md.settings import MdSettings
from retcom_market.md.smartapi import SmartApiClient, SmartApiError, parse_candles
from retcom_market.md.ws import (
    QUOTE,
    SNAP,
    PacketError,
    Subscriptions,
    Tick,
    decode,
    encode_for_test,
    sub_message,
)
from retcom_market.sim.types import Exchange, Kind, Level, Settlement

D = Decimal
TS = datetime(2026, 12, 8, 4, 0, tzinfo=UTC)


# ------------------------------------------------------------------ websocket decoder
def _snap(ex: int = 2, tok: str = "43650") -> Tick:
    return Tick(
        mode=SNAP,
        exchange_type=ex,
        token=tok,
        seq=7,
        exch_ts=TS,
        ltp=D("167.05"),
        last_qty=65,
        atp=D("166.5"),
        volume=123456,
        total_buy=D("1000"),
        total_sell=D("2000"),
        open=D("150"),
        high=D("170"),
        low=D("149.5"),
        close=D("155"),
        ltt=TS,
        oi=987654,
        bids=(Level(D("167"), 650), Level(D("166.95"), 130)),
        asks=(Level(D("167.1"), 325),),
        upper_circuit=D("400"),
        lower_circuit=D("0.05"),
        high_52w=D("500"),
        low_52w=D("1"),
    )


def test_snapquote_roundtrip() -> None:
    t = _snap()
    out = decode(encode_for_test(t))
    assert out == t
    q = out.to_quote()
    assert q.best_bid == D("167") and q.best_ask == D("167.1") and q.oi == 987654


def test_currency_scaling_and_quote_mode() -> None:
    t = Tick(
        mode=QUOTE,
        exchange_type=13,
        token="1234",
        seq=1,
        exch_ts=TS,
        ltp=D("83.1225"),
        atp=D("83.12"),
        volume=10,
        total_buy=D(0),
        total_sell=D(0),
        open=D("83"),
        high=D("83.2"),
        low=D("83"),
        close=D("83.05"),
    )
    buf = encode_for_test(t)
    assert len(buf) == 123
    assert decode(buf).ltp == D("83.1225")


@pytest.mark.parametrize(
    "buf", [b"\x01" * 10, bytes([9]) + b"\x00" * 60, bytes([3, 1]) + b"\x00" * 100]
)
def test_bad_packets(buf: bytes) -> None:
    with pytest.raises(PacketError):
        decode(buf)


def test_subscriptions_one_mode_per_token() -> None:
    s = Subscriptions()
    assert s.add(1, 2, ["1", "2"]) == ["1", "2"]
    assert s.add(1, 2, ["1"]) == []
    assert s.add(3, 2, ["1"]) == ["1"]
    assert s.mode_of("1") == 3 and s.count() == 2
    msg = json.loads(sub_message(1, 3, {2: ["1"]}))
    assert msg["params"]["tokenList"] == [{"exchangeType": 2, "tokens": ["1"]}]


# ------------------------------------------------------------------ instrument master
ROWS = [
    {
        "token": "2885",
        "symbol": "RELIANCE-EQ",
        "name": "RELIANCE",
        "expiry": "",
        "strike": "-1",
        "lotsize": "1",
        "instrumenttype": "",
        "exch_seg": "NSE",
        "tick_size": "10.000000",
    },
    {
        "token": "99926000",
        "symbol": "Nifty 50",
        "name": "NIFTY",
        "expiry": "",
        "strike": "0",
        "lotsize": "1",
        "instrumenttype": "AMXIDX",
        "exch_seg": "NSE",
        "tick_size": "-1",
    },
    {
        "token": "43650",
        "symbol": "NIFTY08DEC2625700CE",
        "name": "NIFTY",
        "expiry": "08DEC2026",
        "strike": "2570000.000000",
        "lotsize": "65",
        "instrumenttype": "OPTIDX",
        "exch_seg": "NFO",
        "tick_size": "5.000000",
    },
    {
        "token": "50001",
        "symbol": "RELIANCE29DEC26FUT",
        "name": "RELIANCE",
        "expiry": "29DEC2026",
        "strike": "-1",
        "lotsize": "500",
        "instrumenttype": "FUTSTK",
        "exch_seg": "NFO",
        "tick_size": "10",
    },
    {
        "token": "60001",
        "symbol": "GOLD05FEB27FUT",
        "name": "GOLD",
        "expiry": "05FEB2027",
        "strike": "-1",
        "lotsize": "1",
        "instrumenttype": "FUTCOM",
        "exch_seg": "MCX",
        "tick_size": "100",
    },
    {
        "token": "60002",
        "symbol": "GOLD26JAN27130000CE",
        "name": "GOLD",
        "expiry": "26JAN2027",
        "strike": "13000000",
        "lotsize": "1",
        "instrumenttype": "OPTFUT",
        "exch_seg": "MCX",
        "tick_size": "50",
    },
    {
        "token": "70001",
        "symbol": "OLD01JAN26FUT",
        "name": "OLD",
        "expiry": "01JAN2026",
        "strike": "-1",
        "lotsize": "1",
        "instrumenttype": "FUTSTK",
        "exch_seg": "NFO",
        "tick_size": "5",
    },
    {"token": "x", "symbol": "BAD", "exch_seg": "NSE"},
    {"token": "1", "symbol": "NCDEX", "exch_seg": "NCX_FO"},
]


def test_master_universe() -> None:
    u = build_universe(ROWS, today=date(2026, 12, 5))
    by = {i.token: i for i in u.instruments}
    assert u.rejected == 1 and set(by) == {"2885", "99926000", "43650", "50001", "60001", "60002"}
    assert by["2885"].tick_size == D("0.10") and by["2885"].kind is Kind.EQ
    ce = by["43650"]
    assert ce.kind is Kind.CE and ce.strike == D(25700) and ce.tick_size == D("0.05")
    assert ce.settlement is Settlement.CASH and ce.underlying_token == "99926000"
    assert by["50001"].settlement is Settlement.PHYSICAL and by["50001"].underlying_token == "2885"
    assert by["60002"].settlement is Settlement.DEVOLVE and by["60002"].underlying_token == "60001"
    assert by["60001"].exchange is Exchange.MCX and by["60001"].settlement is Settlement.PHYSICAL


def test_parse_row_rejects_bad_expiry() -> None:
    from retcom_market.md.instruments import MasterRowError

    with pytest.raises(MasterRowError):
        parse_row({"token": "1", "symbol": "X", "exch_seg": "nse_fo", "expiry": "2026-12-08"})


# ------------------------------------------------------------------ rate limiter
def test_memory_limiter_waits() -> None:
    clock = [0.0]
    slept: list[float] = []

    async def sleep(s: float) -> None:
        slept.append(s)
        clock[0] += s

    lim = MemoryLimiter(
        {"k": Budget(per_second=2, per_minute=3)}, clock=lambda: clock[0], sleep=sleep
    )

    async def run() -> None:
        for _ in range(4):
            await lim.acquire("k")

    asyncio.run(run())
    assert slept and clock[0] >= 59  # 4th call must wait for the minute window


class FakeRedis:
    def __init__(self) -> None:
        self.d: dict[str, int] = {}

    async def incr(self, name: str) -> int:
        self.d[name] = self.d.get(name, 0) + 1
        return self.d[name]

    async def expire(self, name: str, time: int) -> bool:
        return True


def test_redis_limiter_blocks_over_budget() -> None:
    clock = [100.0]

    async def sleep(s: float) -> None:
        clock[0] += s

    lim = RedisLimiter(
        FakeRedis(), {"k": Budget(per_second=1)}, clock=lambda: clock[0], sleep=sleep
    )

    async def run() -> None:
        await lim.acquire("k")
        await lim.acquire("k")

    asyncio.run(run())
    assert clock[0] >= 101


# ------------------------------------------------------------------ REST client
def _settings() -> MdSettings:
    return MdSettings(
        _env_file=None,
        angel_api_key=SecretStr("k" * 8),  # type: ignore[call-arg]
        angel_client_code=SecretStr("C1"),
        angel_pin=SecretStr("1111"),
        angel_totp_secret=SecretStr("JBSWY3DPEHPK3PXP"),
    )


def _ok(data: object) -> httpx.Response:
    return httpx.Response(
        200, json={"status": True, "message": "SUCCESS", "errorcode": "", "data": data}
    )


TOKENS = {"jwtToken": "j" * 20, "refreshToken": "r" * 20, "feedToken": "f" * 20}


def test_client_login_candles_and_refresh() -> None:
    calls: list[str] = []
    state = {"expired": True}

    def handler(req: httpx.Request) -> httpx.Response:
        calls.append(req.url.path)
        assert req.headers["X-PrivateKey"] == "k" * 8
        if req.url.path.endswith("loginByPassword"):
            body = json.loads(req.content)
            assert body["totp"] == "123456"
            return _ok(TOKENS)
        if req.url.path.endswith("generateTokens"):
            return _ok(TOKENS)
        if req.url.path.endswith("getCandleData"):
            if state["expired"]:
                state["expired"] = False
                return httpx.Response(
                    200,
                    json={
                        "status": False,
                        "errorcode": "AG8001",
                        "message": "Invalid Token",
                        "data": None,
                    },
                )
            return httpx.Response(
                200,
                content=b'{"status":true,"data":[["2026-12-04T09:15:00+05:30",'
                b"1000.5,1002.25,999.1,1001.0,12345]]}",
            )
        return httpx.Response(404)

    async def run() -> list[object]:
        c = SmartApiClient(
            _settings(),
            transport=httpx.MockTransport(handler),
            totp_now=lambda s: "123456",
            limiter=MemoryLimiter(),
        )
        try:
            return list(
                await c.candles(
                    "NSE",
                    "2885",
                    "ONE_MINUTE",
                    datetime(2026, 12, 4, 3, 45, tzinfo=UTC),
                    datetime(2026, 12, 4, 10, 0, tzinfo=UTC),
                )
            )
        finally:
            await c.close()

    candles = asyncio.run(run())
    assert len(candles) == 1
    c0 = candles[0]
    assert c0.open == D("1000.5") and c0.ts == datetime(2026, 12, 4, 3, 45, tzinfo=UTC)  # type: ignore[attr-defined]
    assert any(p.endswith("generateTokens") for p in calls)


def test_client_rejects_unsupported_history_and_missing_creds() -> None:
    with pytest.raises(SmartApiError):
        SmartApiClient(MdSettings(_env_file=None))  # type: ignore[call-arg]

    async def run() -> None:
        c = SmartApiClient(
            _settings(),
            transport=httpx.MockTransport(lambda r: _ok(TOKENS)),
            totp_now=lambda s: "1",
        )
        try:
            await c.candles("CDS", "1", "ONE_DAY", TS, TS.replace(day=9))
        finally:
            await c.close()

    with pytest.raises(SmartApiError, match="unsupported_exchange"):
        asyncio.run(run())


def test_parse_candles_validates() -> None:
    bad = ["2026-12-04T09:15:00+05:30", 10, 9, 8, "9.5", 1]  # high < open
    with pytest.raises(SmartApiError):
        parse_candles([bad])  # all rows bad -> reject the response
    good = [[f"2026-12-04T09:{15 + i:02d}:00+05:30", 10, 11, 9, "10.5", 5] for i in range(30)]
    out = parse_candles([*good, bad])  # 1 bad of 31 (< 5%) -> dropped, the rest kept
    assert len(out) == 30 and out[0].ts.tzinfo is not None
    with pytest.raises(SmartApiError):
        parse_candles([*good[:10], bad])  # 1 of 11 (> 5%) -> reject
    with pytest.raises(SmartApiError):
        parse_candles([["2026-12-04T09:15:00+05:30", 1]])  # malformed row
    assert parse_candles(None) == []

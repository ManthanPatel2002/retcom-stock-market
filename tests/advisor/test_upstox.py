import json
from datetime import date
from decimal import Decimal

import httpx
import pytest

from retcom_market.advisor.data.upstox import BrokerDataError, UpstoxClient, parse_chain


def row(k, cb, ca, pb, pa, oi=65000):
    side = lambda b, a: {  # noqa: E731
        "market_data": {
            "bid_price": b,
            "ask_price": a,
            "oi": oi,
            "prev_oi": oi - 6500,
            "volume": 13000,
        },
        "option_greeks": {"iv": 14.2},
    }
    return {
        "strike_price": k,
        "underlying_spot_price": 25010.5,
        "call_options": side(cb, ca),
        "put_options": side(pb, pa),
    }


PAYLOAD = {
    "status": "success",
    "data": [row(25100, 80, 81, 160, 161), row(25000, 130, 131, 110, 111)],
}


def test_parse_chain_sorts_and_converts_units_to_lots():
    c = parse_chain(PAYLOAD, "NIFTY", 65)
    assert [s.strike for s in c.strikes] == [Decimal(25000), Decimal(25100)]
    assert c.spot == Decimal("25010.5")
    q = c.strikes[0].call
    assert (q.oi, q.oi_change, q.volume) == (1000, 100, 200)
    assert q.iv == Decimal("14.2") and c.is_index


@pytest.mark.parametrize(
    "bad",
    [
        {"status": "error", "data": []},
        {"status": "success", "data": []},
        {"status": "success", "data": [row(25000, -1, 1, 1, 1)]},
        {"status": "success", "data": [row(25000, "nan", 1, 1, 1)]},
        {"status": "success", "data": [row(25000, True, 1, 1, 1)]},
    ],
)
def test_parse_chain_rejects_bad_data(bad):
    with pytest.raises(BrokerDataError):
        parse_chain(bad, "NIFTY", 65)


def test_client_sends_token_and_maps_errors():
    seen = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen["auth"] = req.headers["Authorization"]
        seen["path"] = req.url.path
        if req.url.params["expiry_date"] == "2026-12-15":
            return httpx.Response(401)
        return httpx.Response(200, content=json.dumps(PAYLOAD).encode())

    cl = UpstoxClient("tok", httpx.Client(transport=httpx.MockTransport(handler)))
    chain = cl.option_chain("nifty", date(2026, 12, 8), 65)
    assert seen == {"auth": "Bearer tok", "path": "/v2/option/chain"} and len(chain.strikes) == 2
    with pytest.raises(BrokerDataError, match="token_expired"):
        cl.option_chain("NIFTY", date(2026, 12, 15), 65)
    with pytest.raises(BrokerDataError, match="unknown_underlying"):
        cl.option_chain("XYZ", date(2026, 12, 8), 65)
    with pytest.raises(BrokerDataError):
        UpstoxClient("")

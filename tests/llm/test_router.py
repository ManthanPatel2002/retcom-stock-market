"""OpenRouter client + model router against a fake HTTP transport: routing, free-only, fallback,
rate limits, timeouts, invalid JSON, budgets, and no key in logs, errors or the database."""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal

import httpx
import pytest
from pydantic import BaseModel, ConfigDict, Field, SecretStr, ValidationError
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from retcom_market.advisor import db
from retcom_market.llm.config import RoleCfg, default_cfg, load
from retcom_market.llm.errors import LlmError
from retcom_market.llm.openrouter import OpenRouter, strict_schema
from retcom_market.llm.router import ModelRouter, parse

KEY = "sk-or-test-SECRET-123"
T0 = datetime(2026, 12, 28, 6, 0, tzinfo=UTC)
GLM, INT, AUTO = "z-ai/glm-5.3:free", "prime-intellect/intellect-4:free", "openrouter/free"


class Item(BaseModel):
    model_config = ConfigDict(extra="forbid")
    side: Literal["buy", "sell"]
    strength: Decimal = Field(ge=0, le=1)


class Out(BaseModel):
    model_config = ConfigDict(extra="forbid")
    note: str = Field(max_length=20)
    items: list[Item] = Field(max_length=3)


GOOD = json.dumps({"note": "ok", "items": [{"side": "buy", "strength": 0.6}]})


def model(mid: str, price: str = "0", params: tuple[str, ...] = ("structured_outputs",)) -> Any:
    return {"id": mid, "context_length": 1000, "supported_parameters": list(params),
            "pricing": {"prompt": price, "completion": price}}  # fmt: skip


def reply(text: str, mid: str = GLM, **kw: Any) -> httpx.Response:
    return httpx.Response(200, json={
        "model": mid, "choices": [{"message": {"content": text}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5, "cost": 0}, **kw})  # fmt: skip


@pytest.fixture
def engine(tmp_path: Path) -> Engine:
    eng = db.make_engine(f"sqlite:///{tmp_path / 't.db'}")
    db.create_all_sqlite(eng)
    return eng


class Net:
    def __init__(self, *replies: httpx.Response | Exception, models: list[Any] | None = None):
        self.replies = list(replies)
        self.models = [model(GLM), model(INT), model(AUTO)] if models is None else models
        self.sent: list[dict[str, Any]] = []
        self.auth: list[str | None] = []

    def __call__(self, req: httpx.Request) -> httpx.Response:
        if req.url.path.endswith("/models"):
            assert "authorization" not in req.headers
            return httpx.Response(200, json={"data": self.models})
        self.sent.append(json.loads(req.content))
        self.auth.append(req.headers.get("authorization"))
        r = self.replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


def make(engine: Engine, net: Callable[[httpx.Request], httpx.Response], key: str | None = KEY,
         **limits: int) -> tuple[ModelRouter, list[float]]:  # fmt: skip
    cfg = default_cfg()
    role = RoleCfg(models=(GLM, INT, AUTO), max_tokens=4000)  # fixed: llm.toml changes often
    cfg = cfg.model_copy(update={"roles": {k: role for k in cfg.roles}})
    limits = {"summary_reserve": 0, **limits}
    cfg = cfg.model_copy(update={"limits": cfg.limits.model_copy(update=limits)})
    slept: list[float] = []
    cl = OpenRouter(cfg.openrouter, SecretStr(key) if key else None, httpx.MockTransport(net))
    return ModelRouter(engine, cl, cfg, now=lambda: T0, sleep=slept.append), slept


def calls(engine: Engine) -> list[db.LlmCall]:
    with Session(engine) as s:
        return list(s.scalars(select(db.LlmCall).order_by(db.LlmCall.id)))


def test_routes_by_role_with_strict_schema_and_logs_usage(engine: Engine) -> None:
    net = Net(reply(GOOD))
    r, _ = make(engine, net)
    a = r.ask("news", "sys", "user", Out, session_id="s1")
    assert (a.model, a.requests, a.value.items[0].strength) == (GLM, 1, Decimal("0.6"))
    body = net.sent[0]
    assert body["models"] == [GLM, INT, AUTO] and body["provider"]["require_parameters"] is True
    assert body["response_format"]["json_schema"]["strict"] is True
    assert net.auth == [f"Bearer {KEY}"]
    (c,) = calls(engine)
    assert (c.status, c.model, c.prompt_tokens, c.session_id) == ("ok", GLM, 10, "s1")
    assert c.cost_usd == 0 and len(c.prompt_sha256) == 64


def test_only_available_free_structured_models_are_requested(engine: Engine) -> None:
    net = Net(reply(GOOD, AUTO), models=[model(GLM, "0.000001"), model(INT, params=("tools",)),
                                         model(AUTO)])  # fmt: skip
    r, _ = make(engine, net)
    assert r.usable("news") == [AUTO]
    r.ask("news", "s", "u", Out)
    assert net.sent[0]["models"] == [AUTO]
    none, _ = make(engine, Net(models=[]))
    with pytest.raises(LlmError) as e:
        none.ask("news", "s", "u", Out)
    assert e.value.code == "no_model"


def test_invalid_json_is_retried_once_with_another_first_model(engine: Engine) -> None:
    net = Net(reply("not json"), reply(f"```json\n{GOOD}\n```", INT))
    r, _ = make(engine, net)
    assert r.ask("news", "s", "u", Out).requests == 2
    assert net.sent[1]["models"] == [INT, AUTO, GLM]
    bad = '{"note": "ok", "items": [], "extra": 1}'
    r2, _ = make(engine, Net(reply(bad), reply(bad)))
    with pytest.raises(LlmError) as e:
        r2.ask("news", "s", "u", Out)
    assert e.value.code == "invalid_output" and e.value.transient


def test_minute_limit_waits_once_and_daily_limit_does_not(engine: Engine) -> None:
    soon = str(int((T0 + timedelta(seconds=30)).timestamp() * 1000))
    late = str(int((T0 + timedelta(hours=9)).timestamp() * 1000))
    limited = lambda v: httpx.Response(429, headers={"X-RateLimit-Reset": v}, json={})  # noqa: E731
    r, slept = make(engine, Net(limited(soon), reply(GOOD)))
    assert r.ask("news", "s", "u", Out).requests == 2 and slept == [30.0]
    r, slept = make(engine, Net(limited(late)))
    with pytest.raises(LlmError) as e:
        r.ask("news", "s", "u", Out)
    assert e.value.code == "rate_limited" and slept == []


@pytest.mark.parametrize(
    ("resp", "code"),
    [
        (httpx.Response(401, json={}), "auth"),
        (httpx.Response(402, json={}), "budget"),
        (httpx.Response(503, json={}), "provider_error"),
        (httpx.Response(200, json={"error": {"code": 502, "message": "x"}}), "provider_error"),
        (httpx.Response(200, json={"choices": []}), "provider_error"),
        (httpx.Response(200, content=b"<html>"), "provider_error"),
        (httpx.Response(200, json={"choices": [{"error": {"code": 408}}]}), "timeout"),
        (httpx.ReadTimeout("t"), "timeout"),
        (httpx.ConnectError("c"), "connection"),
    ],
)
def test_failures_have_stable_codes(engine: Engine, resp: Any, code: str) -> None:
    r, _ = make(engine, Net(resp))
    with pytest.raises(LlmError) as e:
        r.ask("news", "s", "u", Out)
    assert e.value.code == code
    assert calls(engine)[0].error_code == code


def test_missing_key_makes_no_request(engine: Engine) -> None:
    for key in (None, "  "):
        net = Net()
        r, _ = make(engine, net, key)
        with pytest.raises(LlmError) as e:
            r.ask("news", "s", "u", Out)
        assert e.value.code == "not_configured" and net.sent == [] and calls(engine) == []


def test_session_and_daily_budgets_count_failures(engine: Engine) -> None:
    r, _ = make(engine, Net(httpx.Response(503, json={}), reply(GOOD), reply(GOOD)),
                session_requests=2, daily_requests=3)  # fmt: skip
    with pytest.raises(LlmError):
        r.ask("news", "s", "u", Out, session_id="a")
    r.ask("news", "s", "u", Out, session_id="a")
    with pytest.raises(LlmError) as e:
        r.ask("news", "s", "u", Out, session_id="a")
    assert e.value.code == "budget"
    r.ask("news", "s", "u", Out, session_id="b")
    with pytest.raises(LlmError) as e:
        r.ask("news", "s", "u", Out, session_id="c")
    assert e.value.code == "budget" and len(calls(engine)) == 3


def test_requests_are_kept_for_the_two_final_summaries(engine: Engine) -> None:
    r, _ = make(engine, Net(*[reply(GOOD)] * 3), session_requests=3, summary_reserve=2)
    r.ask("news", "s", "u", Out, session_id="a")
    with pytest.raises(LlmError) as e:
        r.ask("technical", "s", "u", Out, session_id="a")
    assert e.value.code == "budget"
    r.ask("reviewer", "s", "u", Out, session_id="a")
    assert r.ask("advisor", "s", "u", Out, session_id="a").requests == 1


def test_default_models_leave_room_for_reasoning(engine: Engine) -> None:
    cfg, net = default_cfg(), Net(reply(GOOD))
    assert all("openrouter/free" not in x.models for x in cfg.roles.values())  # picks any model
    assert all(x.max_tokens >= 8000 and len(x.models) >= 2 for x in cfg.roles.values())
    make(engine, net)[0].ask("news", "s", "u", Out)
    assert net.sent[0]["reasoning"] == {"effort": "low"}


def test_a_model_that_keeps_failing_is_put_aside(engine: Engine) -> None:
    r, _ = make(engine, Net(*[httpx.Response(503, json={})] * 3))
    for _ in range(3):
        with pytest.raises(LlmError):
            r.ask("news", "s", "u", Out)
    assert r.unhealthy() == {GLM} and r.usable("news") == [INT, AUTO]


def test_oversized_prompt_is_refused(engine: Engine) -> None:
    net = Net()
    r, _ = make(engine, net, prompt_chars=1000)
    with pytest.raises(LlmError) as e:
        r.ask("news", "s", "u" * 1000, Out)
    assert e.value.code == "prompt_too_large" and net.sent == []


def test_the_key_never_leaks(engine: Engine, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    r, _ = make(engine, Net(httpx.Response(401, json={"error": {"message": KEY}})))
    with pytest.raises(LlmError) as e:
        r.ask("news", "s", "u", Out)
    row = calls(engine)[0]
    dump = " ".join(str(v) for v in vars(row).values()) + repr(r.client) + caplog.text
    assert KEY not in dump + str(e.value) + json.dumps(r.registry(), default=str)


def test_registry_reports_availability_and_usage(engine: Engine) -> None:
    r, _ = make(engine, Net(reply(GOOD), models=[model(GLM)]))
    r.ask("news", "s", "u", Out)
    rows = {x["model"]: x for x in r.registry()}
    assert rows[GLM]["available"] is True and rows[GLM]["free"] is True
    assert rows[INT]["available"] is False and "news" in rows[GLM]["roles"]


def test_strict_schema_is_closed_and_inlined() -> None:
    s = strict_schema(Out)
    assert "$defs" not in json.dumps(s) and "$ref" not in json.dumps(s)
    assert s["additionalProperties"] is False and s["required"] == ["note", "items"]
    assert s["properties"]["items"]["items"]["additionalProperties"] is False


def test_parse_refuses_out_of_range_values() -> None:
    with pytest.raises(LlmError):
        parse('{"note": "ok", "items": [{"side": "buy", "strength": 7}]}', Out)


def test_config_has_every_role_and_only_free_models(tmp_path: Path) -> None:
    cfg = default_cfg()
    assert set(cfg.roles) == {"news", "fundamental", "technical", "fundtech", "options",
                              "reviewer", "advisor"}  # fmt: skip
    for rc in cfg.roles.values():
        assert all(m.endswith((":free", "/free")) for m in rc.models)
    p = tmp_path / "x.toml"
    p.write_text("[openrouter]\nbase_url='http://insecure'\n")
    with pytest.raises(ValidationError):
        load(p)

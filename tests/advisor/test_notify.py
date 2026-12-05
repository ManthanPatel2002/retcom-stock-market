from __future__ import annotations

from typing import Any

import pytest

from retcom_market.advisor import notify


class FakeRedis:
    def __init__(self, fail: bool = False) -> None:
        self.sent: list[tuple[str, str]] = []
        self.fail = fail

    def publish(self, ch: str, body: str) -> None:
        if self.fail:
            raise ConnectionError("down")
        self.sent.append((ch, body))


def test_noop_without_redis(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(notify, "_client", lambda: None)
    assert notify.publish(notify.AGENT, {"x": 1}) is False


def test_publish_and_failure_is_swallowed(monkeypatch: pytest.MonkeyPatch) -> None:
    r = FakeRedis()
    monkeypatch.setattr(notify, "_client", lambda: r)
    assert notify.publish(notify.RECS, {"symbol": "TCS"}) is True
    ch, body = r.sent[0]
    assert ch == "ui:recs" and '"symbol":"TCS"' in body and '"at":' in body
    bad: Any = FakeRedis(fail=True)
    monkeypatch.setattr(notify, "_client", lambda: bad)
    assert notify.publish(notify.AGENT, {}) is False


def test_unknown_channel_rejected() -> None:
    with pytest.raises(ValueError):
        notify.publish("ui:evil", {})

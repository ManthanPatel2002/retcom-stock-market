"""Local overrides, the DB status sink, coverage refresh/report and the CLI (no network)."""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError
from sqlalchemy import Engine, select

from retcom_market.gateway import coverage
from retcom_market.gateway.cli import run
from retcom_market.gateway.registry import Gateway, ProviderStatus
from retcom_market.gateway.spec import load_specs
from retcom_market.gateway.store import DbStatusSink, stored
from retcom_market.hist import db as hdb
from retcom_market.md import db as mdb
from retcom_market.md.settings import MdSettings

URL = os.environ.get("TEST_DATABASE_URL")
NOW = datetime(2026, 12, 18, 6, 0, tzinfo=UTC)


# ── local overrides ──────────────────────────────────────────────────────────────────────────────
def test_override_enables_a_local_provider_and_sets_an_mcp_endpoint(tmp_path: Path) -> None:
    f = tmp_path / "providers.local.toml"
    f.write_text(
        "[providers.yahoo]\nenabled = false\n"
        "[providers.trademcp.mcp]\n"
        'command = "/opt/trademcp/bin/python"\nargs = ["-m", "trademcp"]\n'
    )
    by = {p.name: p for p in load_specs(local=f).providers}
    assert by["yahoo"].enabled is False
    assert (
        by["trademcp"].mcp is not None and by["trademcp"].mcp.command == "/opt/trademcp/bin/python"
    )
    assert by["trademcp"].mcp.allowed_tools  # allowlist kept from the packaged file


@pytest.mark.parametrize(
    "body",
    [
        '[providers.trademcp]\nterms = "anything"\n',  # terms are not overridable
        "[providers.marketping]\ndaily_quota = 100000\n",  # nor quotas
        '[providers.trademcp.mcp]\nallowed_tools = ["place_order"]\n',  # nor the allowlist
        '[providers.trademcp.mcp]\nenv = { X = "1" }\n',  # nor env
        "[providers.nosuch]\nenabled = true\n",
    ],
)
def test_override_refuses_reviewed_fields(tmp_path: Path, body: str) -> None:
    f = tmp_path / "providers.local.toml"
    f.write_text(body)
    with pytest.raises(ValueError, match=r"providers\.local\.toml"):
        load_specs(local=f)


def test_override_cannot_enable_excluded_or_unverified_mcp(tmp_path: Path) -> None:
    f = tmp_path / "providers.local.toml"
    f.write_text('[providers.indian_market_mcp]\nenabled = true\nverification = "verified"\n')
    with pytest.raises(ValidationError):
        load_specs(local=f)
    f.write_text("[providers.marketping]\nenabled = true\n")  # still unverified
    with pytest.raises(ValidationError):
        load_specs(local=f)


# ── CLI without DB/network ───────────────────────────────────────────────────────────────────────
def settings(tmp_path: Path, db: str | None = None) -> MdSettings:
    return MdSettings(
        _env_file=None,  # type: ignore[call-arg]
        database_url=db,  # type: ignore[arg-type]
        redis_url=None,
        md_data_dir=tmp_path,
    )


class Args:
    def __init__(self, cmd: str, action: str, **kw: object) -> None:
        self.cmd, self.action = cmd, action
        self.__dict__.update(kw)


def test_cli_list_shows_every_provider_with_terms(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run(settings(tmp_path), Args("providers", "list")) == 0  # type: ignore[arg-type]
    rows = json.loads(capsys.readouterr().out)
    by = {r["name"]: r for r in rows}
    assert by["indian_market_mcp"]["state"] == "excluded"
    assert by["marketping"]["state"] == "unverified" and by["marketping"]["daily_quota"] == 200
    assert by["hist_db"]["state"] == "no_adapter"  # no DB configured in this test
    assert all(r["terms"] for r in rows)


def test_cli_tools_refuses_excluded_and_non_mcp(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run(settings(tmp_path), Args("providers", "tools", name="indian_market_mcp")) == 1  # type: ignore[arg-type]
    assert "excluded" in capsys.readouterr().out
    assert run(settings(tmp_path), Args("providers", "tools", name="yahoo")) == 1  # type: ignore[arg-type]
    assert "not_mcp" in capsys.readouterr().out


def test_cli_coverage_needs_a_database(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(settings(tmp_path), Args("coverage", "report")) == 2  # type: ignore[arg-type]


# ── DB: status sink and coverage ─────────────────────────────────────────────────────────────────
@pytest.fixture(scope="module")
def engine(make_db: Callable[..., Engine]) -> Engine:
    return make_db(mdb.metadata, hdb.metadata)


def test_sink_upserts_throttles_and_restores(engine: Engine) -> None:
    t = [0.0]
    sink = DbStatusSink(engine, min_interval_s=30, clock=lambda: t[0], now=lambda: NOW)
    st = ProviderStatus("yahoo", True, "verified", successes=3, failures=1, latency_ms=120.5)
    sink.record(st, "ok")
    st.successes = 4
    sink.record(st, "ok")  # throttled: same state within 30 s
    assert stored(engine)[0]["successes"] == 3
    sink.record(st, "degraded")  # state change is written at once
    row = stored(engine)[0]
    assert row["successes"] == 4 and row["state"] == "degraded" and row["reliability"] == "0.7143"
    gw = Gateway(load_specs(), {})
    assert sink.restore(gw) == 1 and gw.status("yahoo").successes == 4


def test_coverage_refresh_counts_years_gaps_and_staleness(engine: Engine, tmp_path: Path) -> None:
    days = [
        date(2021, 1, 1) + timedelta(days=i)
        for i in range(0, 6 * 365)
        if (date(2021, 1, 1) + timedelta(days=i)).weekday() < 5
    ]
    with engine.begin() as c:
        c.execute(
            hdb.TradingDay.__table__.insert(),  # type: ignore[attr-defined]
            [{"day": d, "segment": "NSE_EQ", "kind": "normal", "source": "test"} for d in days],
        )
        # 5: SHORT again under a second token, as live hist.securities has for some symbols
        secs = [
            {"security_id": i, "exchange": "NSE", "token": str(i), "kind": "EQ", "symbol": s,
             "series": "EQ", "name": s, "isin": None, "first_seen": days[0],
             "last_seen": days[-1], "active": True}
            for i, s in ((1, "FULL"), (2, "SHORT"), (3, "OLD"), (4, "NONE"), (5, "SHORT"))
        ]  # fmt: skip
        c.execute(hdb.Security.__table__.insert(), secs)  # type: ignore[attr-defined]

        def bars(sid: int, ds: list[date]) -> list[dict[str, object]]:
            return [
                {"security_id": sid, "ts": datetime(d.year, d.month, d.day, 10, tzinfo=UTC),
                 "open_p": 100, "high_p": 110, "low_p": 90, "close_p": 105, "volume": 1,
                 "vintage": days[-1]}
                for d in ds
            ]  # fmt: skip

        t1 = hdb.Candle1d.__table__  # type: ignore[attr-defined]
        c.execute(t1.insert(), bars(1, days))
        c.execute(t1.insert(), bars(2, days[-300:-10]))  # ~1.2 y with a gap ...
        c.execute(t1.insert(), bars(5, days[-5:]))  # ... ending on the second token
        c.execute(t1.insert(), bars(3, days[:200]))  # stopped years ago
    from retcom_market.strategies.data import FUND_FILE

    (tmp_path / FUND_FILE).write_text(
        json.dumps(
            {"schema_version": 2, "rows": {"FULL": [
                {"period_end": f"{y}-03-31", "filed_on": f"{y}-05-01"} for y in range(2020, 2026)
            ]}}
        )
    )  # fmt: skip
    written = coverage.refresh(engine, tmp_path, now=lambda: NOW)
    assert written == {"bars_1d": 4, "fundamentals": 1}
    with engine.connect() as c:
        rows = {
            r.symbol: r
            for r in c.execute(
                select(mdb.DataCoverage).where(mdb.DataCoverage.category == "bars_1d")
            )
        }
    assert rows["FULL"].status == "ok" and rows["FULL"].gaps == 0
    assert rows["FULL"].years >= Decimal(5)
    assert rows["SHORT"].status == "partial" and rows["SHORT"].gaps == 5
    assert rows["OLD"].status == "stale"
    assert rows["NONE"].status == "missing" and rows["NONE"].rows == 0
    rep = coverage.report(engine)
    assert rep["bars_1d"]["symbols"] == 4 and rep["bars_1d"]["at_least_5y"] == 1
    assert rep["fundamentals"]["by_status"] == {"ok": 1}
    assert coverage.refresh(engine, tmp_path, now=lambda: NOW) == written  # idempotent upsert

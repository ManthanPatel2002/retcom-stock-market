"""Evidence packs: only current data, gaps listed, size kept under the limit."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from retcom_market.advisor import store
from retcom_market.research import evidence
from retcom_market.research import phase as ph
from retcom_market.research.config import default_cfg

from .world import FRI_EVENING, SYMS, World, dataset

DAY = date(2026, 12, 18)
M = ph.Market("post_market", DAY, DAY, "")


def pack(engine: Engine, agent: str, data: Any = None, **cfg: int) -> dict[str, Any]:
    sp = evidence.Specialists(data or dataset(DAY), M, FRI_EVENING)
    with Session(engine) as s:
        rid = store.new_run(s, "research", FRI_EVENING)
        return evidence.build(s, agent, rid, sp, M, default_cfg().model_copy(update=cfg))


def test_a_stock_without_the_last_session_is_never_shortlisted(engine: Engine) -> None:
    d = dataset(DAY)
    assert evidence.by_momentum(d, DAY) == ["CCC", "BBB", "AAA"]  # OLD has the best return
    p = pack(engine, "technical-trader", d)
    assert {x["symbol"] for x in p["evidence"]} == set(SYMS)
    assert all(x["as_of"] == "2026-12-18" for x in p["evidence"])


@pytest.mark.parametrize("agent", ["fundamental-trader", "fundtech-trader"])
def test_fundamentals_carry_their_source(engine: Engine, agent: str) -> None:
    p = pack(engine, agent)
    assert {x["symbol"] for x in p["evidence"]} == set(SYMS)
    assert all(x["source"] for x in p["evidence"])


def test_the_options_agent_is_told_what_is_missing(engine: Engine) -> None:
    p = pack(engine, "option-trader")
    assert any("NIFTY: option chain" in x for x in p["missing"])
    assert [x["symbol"] for x in p["evidence"] if x["kind"] == "volatility"] == ["INDIAVIX"]


def test_news_has_ids_and_sources(
    engine: Engine, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    w = World(engine, monkeypatch, tmp_path, FRI_EVENING)
    w.add_news("BBB opens a plant", ["NSE:BBB"])  # the format the news service stores
    p = pack(engine, "news-trader")
    assert {x["symbol"] for x in p["evidence"]} == {"AAA", "BBB"}
    assert all("tier 1" in x["source"] for x in p["evidence"])


def test_a_large_pack_is_cut_and_says_so(engine: Engine) -> None:
    full = pack(engine, "technical-trader")
    size = len(json.dumps(full, default=str))
    p = pack(engine, "technical-trader", max_evidence_chars=size - 100)
    assert len(p["evidence"]) < len(full["evidence"])
    assert "left out" in p["missing"][-1]


def test_no_data_gives_an_empty_pack_with_the_reason(engine: Engine) -> None:
    p = pack(engine, "technical-trader", dataset(DAY - timedelta(days=30)))
    assert p["evidence"] == [] and "no evidence with data up to 2026-12-18" in p["missing"][0]
    assert p["now"] == datetime(2026, 12, 18, 12, 30, tzinfo=UTC).isoformat()

"""Whole research sessions on a real queue: the happy path, failures, cancel, retry, restarts."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from retcom_market.advisor import db
from retcom_market.jobs import queue
from retcom_market.research import session as rs
from retcom_market.research import stages, view

from .world import FRI_EVENING, JOBS, SAT_MORNING, World, idea

Make = Callable[[datetime], World]


@pytest.fixture
def make(engine: Engine, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Make:
    return lambda now: World(engine, monkeypatch, tmp_path, now)


@pytest.fixture
def w(make: Make) -> World:
    return make(FRI_EVENING)


def test_full_session(w: World) -> None:
    w.models.ideas["fundtech-trader"] = [idea("swing_ft", target_r=2.5)]
    w.models.ideas["technical-trader"] = [idea("", "new_rule", "Trade gap fills after results.")]
    sid, created = w.start()
    assert created
    w.spin()
    v = w.see(sid)
    assert v["status"] == "completed", (v["error"], v["stages"])
    assert v["progress"] == 100 and set(w.status(sid).values()) == {"completed"}
    assert (v["phase"], v["session_day"]) == ("post_market", "2026-12-18")
    # five agents read evidence and answered through the router
    assert [a["agent"] for a in v["agents"]] == list(rs.AGENT_ORDER)
    tech = next(a for a in v["agents"] if a["agent"] == "technical-trader")
    assert tech["model"] and tech["evidence_count"] > 0 and "OLD" not in tech["symbols"]
    assert v["llm"]["requests"] == 7 and v["llm"]["failed"] == 0
    # the idea became version 2 of its own strategy, was tested once, and failed the gates
    (h,) = [x for x in v["hypotheses"] if x["kind"] == "param_change"]
    assert (h["strategy_id"], h["version"], h["status"]) == ("swing_ft", 2, "failed")
    assert h["result"]["out_of_sample"]["trades"] == 25
    assert [x.status for x in w.versions("swing_ft")] == ["candidate", "paper"]
    assert sum("backtest" in c for c in w.commands) == 1
    assert "--final" not in w.commands[-1]  # the locked window stays locked
    # the other idea needs new rules: it waits in the idea queue
    assert [r.text for r in w.rows(db.ResearchRequest)] == ["Trade gap fills after results."]
    # paper trades trace back to the session's run
    assert all(t["strategy_id"] == "swing_ft" for t in v["paper_trades"])
    assert all(r.run_id == v["run_id"] for r in w.rows(db.Recommendation))
    assert v["advisor"]["headline"] == "No idea qualified."


def test_one_session_at_a_time_and_no_double_click(w: World) -> None:
    sid, first = w.start("click-0001")
    assert first and w.start("click-0001") == (sid, False)
    assert w.start("click-0002", user=2) == (sid, False)
    assert len(w.rows(db.ResearchSession)) == 1
    with pytest.raises(rs.ResearchError, match="idempotency"):
        w.start("x")


def test_the_same_click_after_the_session_ended_starts_nothing(w: World) -> None:
    sid, _ = w.start("click-0001")
    w.spin()
    assert w.start("click-0001") == (sid, False)
    other, created = w.start("click-0002")
    assert created and other != sid


def test_daily_limit(w: World) -> None:
    for i in range(8):
        sid, _ = w.start(f"click-{i:04}")
        rs.cancel(w.engine, JOBS, sid, w.t)
    with pytest.raises(rs.ResearchError, match="daily limit"):
        w.start("click-9999")


def test_without_a_key_the_agents_fail_but_the_scan_and_risk_steps_finish(w: World) -> None:
    w.key = None
    sid, _ = w.start()
    w.spin()
    v = w.see(sid)
    st = w.status(sid)
    assert v["status"] == "partial" and st["consensus"] == "completed"
    assert {st[rs.agent_key(a)] for a in rs.AGENT_ORDER} == {"failed"}
    assert all("OPENROUTER_API_KEY" in a["error"] for a in v["agents"])
    assert v["llm"]["requests"] == 0 and w.rows(db.AgentReportRow) == []
    assert v["candidates"] and v["can_retry"]


def test_one_agent_down_does_not_stop_the_others_and_retry_reruns_only_it(w: World) -> None:
    w.models.down = {"news-trader"}
    sid, _ = w.start()
    w.spin()
    st = w.status(sid)
    assert st["agent:news-trader"] == "failed" and st["agent:technical-trader"] == "completed"
    assert w.see(sid)["status"] == "partial"
    run_id, recs = w.see(sid)["run_id"], len(w.rows(db.Recommendation))
    reports = Counter(r.agent for r in w.rows(db.AgentReportRow))
    w.models.down = set()
    rs.retry(w.engine, JOBS, sid, w.t)
    w.spin()
    v = w.see(sid)
    assert v["status"] == "completed" and v["run_id"] == run_id
    again = Counter(r.agent for r in w.rows(db.AgentReportRow))
    assert again - reports == Counter({"news-trader": 1})
    assert len(w.rows(db.Recommendation)) == recs  # nothing published twice
    with pytest.raises(rs.ResearchError, match="cannot be retried"):
        rs.retry(w.engine, JOBS, sid, w.t)


def test_retry_has_a_time_limit(w: World) -> None:
    w.key = None
    sid, _ = w.start()
    w.spin()
    with pytest.raises(rs.ResearchError, match="too old"):
        rs.retry(w.engine, JOBS, sid, w.t + timedelta(hours=13))


def test_missing_price_data_fails_the_session_without_inventing_any(w: World) -> None:
    w.current = (0, 3)
    sid, _ = w.start()
    w.spin()
    v = w.see(sid)
    st = w.status(sid)
    # the scan still runs on what is stored; here the fake market has data, so only refresh fails
    assert st["refresh"] == "failed" and v["status"] == "partial"
    assert any("no daily prices" in x for x in v["summary"]["warnings"])


def test_a_failed_price_download_is_named_and_partial_data_is_used(
    w: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("retcom_market.gateway.coverage.refresh", lambda *_a: None)

    def broken(_argv: list[str]) -> None:
        w.current = (left, 3)
        raise RuntimeError("exit code 1: secret detail")

    for left, status, text in ((0, "failed", "download failed"), (2, "completed", "2 of 3")):
        w.current, w.on_command = (0, 3), broken
        sid, _ = w.start(f"click-000{left}")
        w.spin()
        v = w.see(sid)
        assert w.status(sid)["refresh"] == status
        assert any(text in x for x in v["summary"]["warnings"]) and "secret" not in str(v)


def test_a_session_that_stops_shows_what_it_really_finished(w: World) -> None:
    sid, _ = w.start()
    w.spin(until=lambda: w.status(sid)["scan"] == "completed")
    rs.cancel(w.engine, JOBS, sid, w.t)
    w.spin()
    v = w.see(sid)
    done = sum(x["status"] == "completed" for x in v["stages"])
    assert v["progress"] == 100 * done // len(v["stages"]) < 100
    assert not [x for x in v["summary"]["warnings"] if "needs '" in x]


def test_a_weekend_session_is_a_watchlist(make: Make) -> None:
    w = make(SAT_MORNING)
    sid, _ = w.start()
    w.spin()
    v = w.see(sid)
    assert (v["phase"], v["session_day"]) == ("weekend", "2026-12-18")
    assert "watchlist" in v["watchlist_reason"]
    assert w.rows(db.Recommendation) == [] and v["candidates"]


def test_cancel_stops_its_own_jobs_only(w: World) -> None:
    other = queue.enqueue(w.engine, JOBS, "opp_monitor", now=w.t, requested_by="t",
                          run_after=w.t + timedelta(days=1))  # fmt: skip
    sid, _ = w.start()
    w.spin(until=lambda: w.status(sid)["scan"] == "completed")
    rs.cancel(w.engine, JOBS, sid, w.t)
    w.spin()
    v = w.see(sid)
    assert v["status"] == "cancelled" and v["can_retry"]
    jobs = {j.id: j for j in w.rows(db.Job)}
    assert jobs[other].status == "queued"
    assert not [j for j in jobs.values() if j.kind.startswith("research") and j.status == "queued"]
    with pytest.raises(rs.ResearchError, match="already cancelled"):
        rs.cancel(w.engine, JOBS, sid, w.t)


def test_cancel_works_while_no_worker_runs(w: World) -> None:
    sid, _ = w.start()
    assert rs.cancel(w.engine, JOBS, sid, w.t) == "cancelled"
    assert not w.live()


def test_a_restarted_worker_finishes_the_session(w: World) -> None:
    sid, _ = w.start()
    w.spin(until=lambda: w.status(sid)["scan"] == "completed")
    with Session(w.engine) as s, s.begin():  # the old worker dies while agents run
        for j in s.query(db.Job).filter(db.Job.status == "queued"):
            j.status, j.worker, j.attempts = "running", "dead", 1
            j.lease_until = w.t + timedelta(seconds=60)
    w.t += timedelta(minutes=10)
    w.worker = w.new_worker()
    w.spin()
    assert w.see(sid)["status"] == "completed"
    assert Counter(r.agent for r in w.rows(db.AgentReportRow)).most_common(1)[0][1] == 1


def test_a_repeated_job_changes_nothing(w: World) -> None:
    sid, _ = w.start()
    w.spin()
    before = {m: len(w.rows(m)) for m in (db.Run, db.AgentReportRow, db.Recommendation,
                                          db.ResearchHypothesis, db.StrategyVersion)}  # fmt: skip
    ctx = stages.Ctx(w.engine, w.worker.settings, JOBS, lambda: w.t, lambda _p, _n: False)
    for key in ("scan", "agent:technical-trader", "consensus", "hypotheses"):
        out = stages.run_stage(ctx, {"session_id": sid, "stage": key, "attempt": 1})
        assert out["status"] == "already finished"
    assert {m: len(w.rows(m)) for m in before} == before


def test_ideas_are_checked_before_they_cost_a_backtest(w: World) -> None:
    w.models.ideas["fundtech-trader"] = [
        idea("swing_ft", target_r=2.5),
        idea("swing_ft", target_r=2.5, text="The same idea again."),
    ]
    w.models.ideas["technical-trader"] = [idea("swing_ft", target_r=3), idea("nope", x=1)]
    w.models.ideas["news-trader"] = [idea("intraday_news", max_or_pct=99)]
    sid, _ = w.start()
    w.spin()
    got = [(h["agent"], h["status"]) for h in w.see(sid)["hypotheses"]]
    assert Counter(got) == Counter({
        ("fundtech-trader", "failed"): 1,
        ("technical-trader", "rejected"): 2,  # another agent's strategy, unknown strategy
        ("news-trader", "rejected"): 1,  # out of range
    })  # fmt: skip


def test_a_backtest_waits_for_memory_only_so_long(w: World) -> None:
    w.models.ideas["fundtech-trader"] = [idea("swing_ft", target_r=2.5)]
    sid, _ = w.start()
    (w.tmp / "meminfo").write_text("MemTotal: 6000000 kB\nMemAvailable: 900000 kB\n")
    w.spin(until=lambda: w.status(sid).get("consensus") == "completed"
           and w.status(sid).get("backtest:1") == "queued")  # fmt: skip
    w.spin(2, until=lambda: False)
    bt = next(x for x in w.see(sid)["stages"] if x["key"] == "backtest:1")
    assert "memory" in bt["note"]
    w.t += timedelta(hours=4)
    w.spin()
    v = w.see(sid)
    assert w.status(sid)["backtest:1"] == "skipped" and v["status"] == "partial"
    assert [h["status"] for h in v["hypotheses"]] == ["not_tested"]


def test_an_unexpected_error_is_not_shown_to_the_user(
    w: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    def boom(_env: stages.Env) -> stages.Commit:
        raise KeyError("postgresql://user:secret@host/db")

    monkeypatch.setitem(stages.STEPS, "readiness", boom)
    sid, _ = w.start()
    w.spin()
    v = w.see(sid)
    assert v["status"] == "failed" and "secret" not in json.dumps(v)
    assert "internal error (KeyError)" in v["error"]
    assert w.status(sid)["scan"] == "skipped"


def test_the_events_tell_the_story(w: World) -> None:
    sid, _ = w.start()
    w.spin()
    with Session(w.engine) as s:
        ev = view.events(s, sid)
        assert view.events(s, sid, after=ev[-1]["id"]) == []
        assert [x["id"] for x in view.history(s, w.t)] == [sid]
    assert ev[0]["message"].startswith("research started")
    assert ev[-1]["message"] == "research completed"


def test_no_private_data_reaches_the_model(w: World) -> None:
    w.start()
    w.spin()
    sent = json.dumps(w.models.packs).lower()
    assert w.models.packs
    for word in ("holding", "account", "user_id", "email", "sk-test", "capital_inr", "quantity"):
        if word == "holding":
            assert '"holdings"' not in sent
        else:
            assert word not in sent, word

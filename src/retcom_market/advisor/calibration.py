"""Confidence calibration from closed paper trades (market-intelligence Phase 6).

Knowledge: 20-recommendation-playbooks/recommendation-framework.md (never calibrate on in-sample
backtests) and 17-quant/robustness-testing.md. Closed paper trades are the only input: they were
taken live, after the strategy version was fixed, so they are out-of-sample. Backtest trades
carry no confidence score, and the holdout split is never read here.

The confidence score ranks ideas; it is NOT a probability. This module reports, per confidence
band, how many closed trades there were and how often they made money after costs, with a
Wilson 95% interval. A band with fewer than ``MIN_N`` trades is "uncalibrated": the card says so
instead of showing a rate. Brier score and ECE of score/100 are kept as review diagnostics only.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from retcom_market.advisor import db as adb
from retcom_market.ml import metrics

MIN_N = 30  # trades per band (and overall) before a rate is shown
BANDS = ("low", "medium", "high")
CLOSED = ("closed", "stopped")  # entered and exited; expired/invalidated never traded
Z95 = 1.959963984540054
SOURCE = "paper_closed"
INSUFFICIENT = "Insufficient validated data to generate a reliable recommendation."


@dataclass(frozen=True)
class Trade:
    agent: str
    strategy_id: str
    band: str
    score: Decimal
    net_pnl: Decimal
    exit_at: datetime

    @property
    def win(self) -> int:
        return 1 if self.net_pnl > 0 else 0


def wilson(wins: int, n: int, z: float = Z95) -> tuple[float, float] | None:
    if n <= 0:
        return None
    p = wins / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def _r4(x: float | None) -> str | None:
    return None if x is None else f"{x:.4f}"


def band_rows(trades: list[Trade]) -> list[dict[str, Any]]:
    out = []
    for b in BANDS:
        ts = [t for t in trades if t.band == b]
        n, w = len(ts), sum(t.win for t in ts)
        ci = wilson(w, n)
        ok = n >= MIN_N
        out.append({
            "band": b, "n": n, "wins": w,
            "status": "calibrated" if ok else "uncalibrated",
            "win_rate": _r4(w / n) if ok else None,
            "ci_low": _r4(ci[0]) if ok and ci else None,
            "ci_high": _r4(ci[1]) if ok and ci else None,
            "mean_score": _r4(float(sum(t.score for t in ts) / n)) if n else None,
        })  # fmt: skip
    return out


def summarize(
    scope: str, trades: list[Trade], start: datetime | None, end: datetime
) -> adb.CalibrationReport:
    n, w = len(trades), sum(t.win for t in trades)
    y = [t.win for t in trades]
    p = [min(max(float(t.score) / 100, 0.0), 1.0) for t in trades]
    diag: dict[str, Any] = {"min_n": MIN_N}
    if n >= MIN_N:
        diag["score_as_probability"] = {  # review only: the score is not a probability
            "brier": _r4(metrics.brier(y, p)),
            "ece": _r4(metrics.expected_calibration_error(y, p, bins=5)),
        }
    ci = wilson(w, n)
    if n >= MIN_N and ci:
        diag["overall"] = {"win_rate": _r4(w / n), "ci_low": _r4(ci[0]), "ci_high": _r4(ci[1])}
    return adb.CalibrationReport(
        scope=scope[:60], source=SOURCE, window_start=start, window_end=end, n=n, wins=w,
        status="calibrated" if n >= MIN_N else "uncalibrated", bands=band_rows(trades),
        diagnostics=diag,
        note=("" if n >= MIN_N else f"uncalibrated: {n} closed paper trades, need {MIN_N}"),
    )  # fmt: skip


def closed_trades(s: Session, start: datetime | None, end: datetime) -> list[Trade]:
    r, t = adb.Recommendation, adb.PaperTrade
    q = (
        select(r.agent, r.strategy_id, r.confidence_band, r.confidence_score, t.net_pnl, t.exit_at)
        .join(t, t.rec_id == r.id)
        .where(r.status.in_(CLOSED), t.net_pnl.is_not(None), t.exit_at.is_not(None),
               t.exit_at <= end)
    )  # fmt: skip
    if start is not None:
        q = q.where(t.exit_at >= start)
    return [
        Trade(a or "", sid, band, score, pnl, at)
        for a, sid, band, score, pnl, at in s.execute(q).all()
        if band in BANDS and pnl is not None and at is not None  # SQL filters these too
    ]


def scopes(trades: Iterable[Trade]) -> dict[str, list[Trade]]:
    out: dict[str, list[Trade]] = {"all": []}
    for t in trades:
        out["all"].append(t)
        if t.agent:
            out.setdefault(f"agent:{t.agent}", []).append(t)
        out.setdefault(f"strategy:{t.strategy_id}", []).append(t)
    return out


def run(engine: Engine, now: datetime, window_days: int | None = 365) -> dict[str, Any]:
    """Compute and store one report per scope. Returns a summary for the job result."""
    start = None if window_days is None else now - timedelta(days=window_days)
    with Session(engine) as s, s.begin():
        groups = scopes(closed_trades(s, start, now))
        for scope, ts in sorted(groups.items()):
            s.add(summarize(scope, ts, start, now))
    allr = groups["all"]
    return {
        "scopes": len(groups),
        "closed_trades": len(allr),
        "status": "calibrated" if len(allr) >= MIN_N else "uncalibrated",
    }


def latest(s: Session, scope: str = "all") -> adb.CalibrationReport | None:
    c = adb.CalibrationReport
    return s.scalars(
        select(c).where(c.scope == scope).order_by(c.created_at.desc(), c.id.desc()).limit(1)
    ).first()

"""Point-in-time replay of the long-term screen (``analysis/screen.py``): evaluation only.

On the first session of each quarter the screen sees only annual results with ``filed_on`` on or
before that day and bars up to that day's close. Its top picks are bought at the next session's
open and sold at the close ``horizon`` sessions later. The whole holding period must end inside
the window, so a research window never reads later data. Delivery charges
(``advisor.costs.round_trip``) and the rules' slippage are applied on both sides.

Each pick is compared with two benchmarks over the same days:
- NIFTY (no costs);
- the equal-weight average of every stock the screen could evaluate, net of the same costs.
  This isolates the selection effect from the market.

Limits, reported with every result:
- the universe is today's list (survivorship);
- the fundamentals file holds about 4 annual results per company, so early rebalances often
  cannot rank anyone (the coverage table shows it);
- the screen's score is a ranking, not a forecast.
"""

from __future__ import annotations

import argparse
import json
import time as _time
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from statistics import median
from typing import Any

from retcom_market.advisor.costs import Segment, round_trip
from retcom_market.advisor.indicators import Bar
from retcom_market.advisor.rules import Rules, load_rules
from retcom_market.analysis import config as acfg
from retcom_market.analysis import screen
from retcom_market.analysis.replay import _jobs, _wilson
from retcom_market.backtest.walkforward import HoldoutLock
from retcom_market.strategies import data as sdata
from retcom_market.strategies import engine
from retcom_market.strategies.factors import ist_day

D = Decimal
FAMILY = "screen_replay"
NOTIONAL = D(100_000)  # rupees per position; only used for the charge schedule
CALIBRATION_MIN = 30
OPEN = HoldoutLock(date.max)  # for a run whose holdout read was already checked and recorded
LIMITS = (
    "universe as recorded today (survivorship bias)",
    "about 4 annual results per company in the fundamentals file: early rebalances rank few",
    "pledge, surveillance and auditor rules are not checked (the screen's own limits)",
    "NIFTY benchmark has no costs; picks and the universe average pay delivery charges",
)


@dataclass(frozen=True)
class Outcome:
    symbol: str
    rebalance: date
    entry_day: date
    exit_day: date
    score: Decimal | None
    rank: int | None  # 1 = best ranked; None = not ranked (universe member only)
    net_return: float
    nifty_return: float
    max_drawdown: float


def quarter_starts(cal: Sequence[date], start: date, end: date) -> list[date]:
    """First session of each Jan/Apr/Jul/Oct inside ``start``..``end``."""
    out: list[date] = []
    for d in cal:
        new_month = not out or (out[-1].year, out[-1].month) != (d.year, d.month)
        if start <= d <= end and d.month in (1, 4, 7, 10) and new_month:
            out.append(d)
    return out


def _upto(bars: Sequence[Bar], d: date) -> list[Bar]:
    return [b for b in bars if ist_day(b) <= d]


def _bar_on(bars: Sequence[Bar], d: date) -> Bar | None:
    return next((b for b in bars if ist_day(b) == d), None)


def _max_dd(bars: Sequence[Bar], entry: date, exit_: date, buy: Decimal) -> float:
    peak, worst = buy, D(0)
    for b in bars:
        if entry <= ist_day(b) <= exit_:
            peak = max(peak, b.close)
            worst = min(worst, b.close / peak - 1)
    return float(worst)


def _net_return(
    rules: Rules, bars: Sequence[Bar], entry: date, exit_: date, slip: Decimal
) -> tuple[float, float] | None:
    """(net return after slippage and delivery charges, max drawdown), or None without bars."""
    b_in, b_out = _bar_on(bars, entry), _bar_on(bars, exit_)
    if b_in is None or b_out is None or b_in.open <= 0:
        return None
    buy = b_in.open * (1 + slip)
    sell = b_out.close * (1 - slip)
    sell_value = NOTIONAL * sell / buy
    ch = round_trip(
        rules,
        segment=Segment.DELIVERY,
        buy_value=NOTIONAL,
        sell_value=sell_value,
        day=exit_,
        buy_day=entry,
    ).total
    net = (sell_value - NOTIONAL - ch) / NOTIONAL
    return float(net), _max_dd(bars, entry, exit_, buy)


def _summary(xs: Sequence[float]) -> dict[str, Any]:
    if not xs:
        return {"n": 0}
    return {"n": len(xs), "mean": round(sum(xs) / len(xs), 4), "median": round(median(xs), 4)}


def _calibration(outs: Sequence[Outcome]) -> list[dict[str, Any]]:
    ranked = sorted((o for o in outs if o.score is not None), key=lambda o: o.score or D(0))
    if len(ranked) < CALIBRATION_MIN or len({o.score for o in ranked}) < 3:
        return []
    k = len(ranked) // 3
    bands = (ranked[:k], ranked[k : 2 * k], ranked[2 * k :])
    return [
        {
            "band": name,
            "score_range": [str(b[0].score), str(b[-1].score)],
            "n": len(b),
            "excess_vs_nifty": _summary([o.net_return - o.nifty_return for o in b]),
            "beat_nifty": _wilson([o.net_return - o.nifty_return for o in b]),
        }
        for name, b in zip(("low", "mid", "high"), bands, strict=True)
    ]


def run(
    data: engine.Dataset,
    start: date,
    end: date,
    *,
    rules: Rules | None = None,
    cfg: acfg.ScreenCfg | None = None,
    horizon: int = 126,
    lock: HoldoutLock | None = None,
    final: bool = False,
) -> dict[str, Any]:
    """Replay ``start``..``end``. Research mode raises on the holdout; ``final`` reads it once
    (written to the lock's ledger)."""
    (lock or HoldoutLock(engine.HOLDOUT_START)).check(
        end, "final-validation" if final else "research", family=FAMILY, note="screen replay"
    )
    rules = rules or load_rules()
    cfg = cfg or acfg.get().screen
    wide = cfg.model_copy(update={"top_n": 50})  # every ranked name, for calibration
    slip = rules.sim.fills.slippage_bps / D(10_000)
    nifty = data.index.get("NIFTY") or ()
    cal = [ist_day(b) for b in nifty]
    rows = {s: data.fundamentals[s] for s in data.daily if s in data.fundamentals}
    outs: list[Outcome] = []
    periods: list[dict[str, Any]] = []
    for d in quarter_starts(cal, start, end):
        i = cal.index(d)
        if i + horizon >= len(cal) or cal[i + horizon] > end:
            periods.append({"rebalance": d.isoformat(), "skipped": "holding period passes the end"})
            continue
        entry, exit_ = cal[i + 1], cal[i + horizon]
        res = screen.run(
            rows,
            {s: _upto(data.daily[s], d) for s in rows},
            _upto(nifty, d),
            d,
            cfg=wide,
        )
        n_in, n_out = _bar_on(nifty, entry), _bar_on(nifty, exit_)
        if n_in is None or n_out is None:
            continue
        nifty_ret = float(n_out.close / n_in.open - 1)
        rank = {c.symbol: (k + 1, c.score) for k, c in enumerate(res.ranked)}
        here: list[Outcome] = []
        for c in [*res.ranked, *res.unranked, *res.excluded]:
            got = _net_return(rules, data.daily[c.symbol], entry, exit_, slip)
            if got is None:
                continue
            r, sc = rank.get(c.symbol, (None, None))
            here.append(Outcome(c.symbol, d, entry, exit_, sc, r, got[0], nifty_ret, got[1]))
        picks = [o for o in here if o.rank is not None and o.rank <= cfg.top_n]
        uni = [o.net_return for o in here]
        uni_mean = sum(uni) / len(uni) if uni else None
        periods.append(
            {
                "rebalance": d.isoformat(),
                "entry": entry.isoformat(),
                "exit": exit_.isoformat(),
                "screened": res.universe,
                "excluded": len(res.excluded),
                "not_ranked": len(res.unranked),
                "ranked": len(res.ranked),
                "picks": [o.symbol for o in picks],
                "picks_net": _summary([o.net_return for o in picks]).get("mean"),
                "universe_net": None if uni_mean is None else round(uni_mean, 4),
                "nifty": round(nifty_ret, 4),
            }
        )
        outs.extend(here)
    picks = [o for o in outs if o.rank is not None and o.rank <= cfg.top_n]
    uni_by_day: dict[date, list[float]] = {}
    for o in outs:
        uni_by_day.setdefault(o.rebalance, []).append(o.net_return)
    vs_uni = [
        o.net_return - sum(uni_by_day[o.rebalance]) / len(uni_by_day[o.rebalance]) for o in picks
    ]
    excess = [o.net_return - o.nifty_return for o in picks]
    return {
        "family": FAMILY,
        "window": {"start": start.isoformat(), "end": end.isoformat()},
        "mode": "final-validation (holdout, read once)" if final else "research",
        "horizon_sessions": horizon,
        "top_n": cfg.top_n,
        "rebalances": periods,
        "picks": len(picks),
        "measurable": bool(picks),
        "note": None
        if picks
        else "not measurable: the screen ranked no stock on any usable rebalance day",
        "net_return": _summary([o.net_return for o in picks]),
        "excess_vs_nifty": _summary(excess),
        "beat_nifty": _wilson(excess) if excess else None,
        "excess_vs_universe": _summary(vs_uni),
        "beat_universe": _wilson(vs_uni) if vs_uni else None,
        "max_drawdown": _summary([o.max_drawdown for o in picks]),
        "worst_pick": min((o.net_return for o in picks), default=None),
        "calibration": (cal_rows := _calibration(outs)),
        "calibration_note": None
        if cal_rows
        else f"not measurable: fewer than {CALIBRATION_MIN} ranked outcomes or no score spread",
        "outcomes": [
            {
                **asdict(o),
                "rebalance": o.rebalance.isoformat(),
                "entry_day": o.entry_day.isoformat(),
                "exit_day": o.exit_day.isoformat(),
                "score": None if o.score is None else str(o.score),
            }
            for o in picks
        ],
        "limits": list(LIMITS),
    }


def main(argv: Sequence[str] | None = None) -> int:
    """Offline replay over recorded daily bars and the fundamentals file: no database."""
    ap = argparse.ArgumentParser(prog="python -m retcom_market.analysis.screen_replay")
    ap.add_argument(
        "--data-dir", required=True, help="market data dir holding hist/ and fundamentals"
    )
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--universe-cache", help="advisor bar cache (universe.json)")
    src.add_argument(
        "--universe-file", help="recorded universe: [[name, exchange, token, is_index]]"
    )
    ap.add_argument("--start", required=True)
    ap.add_argument("--end", required=True)
    ap.add_argument("--horizon", type=int, default=126, choices=range(20, 253), metavar="20-252")
    ap.add_argument(
        "--final", action="store_true", help="read the locked holdout once (needs --ledger)"
    )
    ap.add_argument("--ledger", help="holdout ledger (JSON lines); required with --final")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    if a.final and not a.ledger:
        ap.error("--final needs --ledger")
    start, end = date.fromisoformat(a.start), date.fromisoformat(a.end)
    jobs = (
        sdata.universe_file(Path(a.universe_file))
        if a.universe_file
        else _jobs(Path(a.universe_cache), 500)
    )
    # Check (and, for --final, record) the holdout read before any bar is loaded.
    HoldoutLock(engine.HOLDOUT_START, Path(a.ledger) if a.ledger else None).check(
        end, "final-validation" if a.final else "research", family=FAMILY, note="screen replay"
    )
    t0 = _time.monotonic()
    data = sdata.build(None, Path(a.data_dir), start, end, fundamentals_mode="ignore", jobs=jobs)
    rep = run(data, start, end, horizon=a.horizon, lock=OPEN, final=a.final)
    rep["seconds"] = round(_time.monotonic() - t0, 1)
    rep["universe"] = {
        "stocks": len(data.daily),
        "with_fundamentals": sum(1 for s in data.daily if s in data.fundamentals),
    }
    Path(a.out).write_text(json.dumps(rep, indent=2, default=str), encoding="utf-8")
    print(
        json.dumps(
            {k: rep[k] for k in ("picks", "net_return", "excess_vs_nifty", "beat_nifty")},
            default=str,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

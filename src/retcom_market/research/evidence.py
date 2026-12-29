"""The evidence pack each trader agent sees: numbers computed by the existing specialists and
strategy code, each with an id, a source and a date. Models read only this pack. It holds market
data, public news and strategy statistics; never accounts, holdings, orders or users.

Everything missing is listed under ``missing``; nothing is estimated to fill a gap."""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping, Sequence
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from retcom_market.advisor import db, store
from retcom_market.advisor.indicators import Bar
from retcom_market.agents import lifecycle
from retcom_market.agents.catalog import meta, strategies_of
from retcom_market.news import query as nq
from retcom_market.news.models import Impact
from retcom_market.research.config import ResearchCfg
from retcom_market.research.phase import Market
from retcom_market.specialists import config as scfg
from retcom_market.specialists import fundamental, fundtech, options, technical
from retcom_market.specialists.contract import SpecialistResult
from retcom_market.specialists.inputs import FundamentalsInput, PriceSeries, Request
from retcom_market.specialists.loaders import option_chain
from retcom_market.strategies.engine import Dataset
from retcom_market.strategies.factors import ist_day

BARS = 420
MOMENTUM_DAYS = 63
FUNDTECH_POOL = 25
UNDERLYINGS = ("NIFTY", "BANKNIFTY")
MAX_OLD_VERSIONS = 6
KIND = "research_evidence"
NOTE = (
    "Shortlists are ranked by a simple rule and are not recommendations. "
    "The stock universe is today's F&O list (survivorship-biased for past years)."
)


def _s(v: Any) -> Any:
    return str(v) if isinstance(v, Decimal | date) else v


class Pack:
    """Evidence items with ids E1, E2, ..."""

    def __init__(self) -> None:
        self.items: list[dict[str, Any]] = []
        self.missing: list[str] = []

    def add(self, kind: str, symbol: str, source: str, as_of: object, data: Any) -> None:
        self.items.append(
            {
                "id": f"E{len(self.items) + 1}",
                "kind": kind,
                "symbol": symbol,
                "source": source,
                "as_of": str(as_of),
                "data": data,
            }
        )

    def specialist(self, r: SpecialistResult, as_of: object) -> None:
        source = next(iter(r.evidence_refs), "") or (r.facts[0].source if r.facts else r.agent)
        data: dict[str, Any] = {
            "status": r.status,
            "facts": {f.key: _s(f.value) for f in r.facts if f.value is not None},
            "levels": [{"kind": x.kind, "price": str(x.price)} for x in r.levels],
            "risks": list(r.risks)[:4],
            "missing": list(r.missing_data)[:4],
        }
        if r.view is not None:
            data["rule_based_bias"] = r.view.bias.value
        self.add(r.agent, r.instrument, source, as_of, data)


# -- shortlists --------------------------------------------------------------------------------
def _series(data: Dataset, sym: str, now: datetime) -> PriceSeries | None:
    bars: Sequence[Bar] = data.daily.get(sym) or data.index.get(sym) or ()
    if not bars:
        return None
    return PriceSeries(sym, tuple(bars[-BARS:]), f"bars1d:{sym}:{ist_day(bars[-1])}",
                       "daily bars (Angel One)", now)  # fmt: skip


def _current(data: Dataset, day: date) -> list[str]:
    """Stocks whose last daily bar is the session's: a stale symbol is never shortlisted."""
    return [s for s, bars in data.daily.items() if bars and ist_day(bars[-1]) == day]


def _momentum(data: Dataset, sym: str) -> Decimal | None:
    bars = data.daily[sym]
    if len(bars) <= MOMENTUM_DAYS or bars[-1 - MOMENTUM_DAYS].close <= 0:
        return None
    return bars[-1].close / bars[-1 - MOMENTUM_DAYS].close - 1


def by_momentum(data: Dataset, day: date) -> list[str]:
    got = [(m, s) for s in _current(data, day) if (m := _momentum(data, s)) is not None]
    return [s for _, s in sorted(got, key=lambda x: (-x[0], x[1]))]


def _unique(first: Iterable[str], then: Iterable[str], n: int) -> list[str]:
    return list(dict.fromkeys([*first, *then]))[:n]


class Specialists:
    """Runs the deterministic specialists on the loaded dataset, once per symbol."""

    def __init__(self, data: Dataset, mkt: Market, now: datetime) -> None:
        self.data, self.day, self.now = data, mkt.session_day, now
        self.cfg = scfg.get()
        self.nifty = _series(data, "NIFTY", now)
        self._tech: dict[str, SpecialistResult] = {}
        self._fund: dict[str, SpecialistResult] = {}

    def request(self, sym: str) -> Request:
        return Request(sym, "swing", self.now, self.day)

    def tech(self, sym: str) -> SpecialistResult:
        if sym not in self._tech:
            self._tech[sym] = technical.run(
                self.request(sym), _series(self.data, sym, self.now), self.cfg, index=self.nifty
            )
        return self._tech[sym]

    def fund(self, sym: str) -> SpecialistResult:
        if sym not in self._fund:
            rows = tuple(self.data.fundamentals.get(sym) or ())
            ps = _series(self.data, sym, self.now)
            sha = str(self.data.fundamentals_meta.get("sha256", ""))[:12]
            fin = FundamentalsInput(rows, f"fund:{sym}:{sha}", "annual reports history")
            self._fund[sym] = fundamental.run(
                self.request(sym),
                fin if rows else None,
                self.cfg,
                price=ps.bars[-1].close if ps else None,
                price_ref=ps.snapshot_id if ps else None,
            )
        return self._fund[sym]

    def by_fundamentals(self) -> list[str]:
        syms = [s for s in _current(self.data, self.day) if s in self.data.fundamentals]
        got = [(r, s) for s in syms if (r := self.fund(s).ranking_score) is not None]
        return [s for _, s in sorted(got, key=lambda x: (-x[0], x[1]))]


# -- strategies ---------------------------------------------------------------------------------
def _stats(m: Mapping[str, Any]) -> dict[str, Any]:
    keep = ("trades", "win_rate", "win_rate_ci95", "expectancy_r", "profit_factor",
            "max_drawdown_pct")  # fmt: skip
    return {k: m[k] for k in keep if m.get(k) is not None}


def strategies(s: Session, agent: str) -> list[dict[str, Any]]:
    out = []
    for strat in strategies_of(agent):
        vs = lifecycle.versions(s, strat.id)
        live = next((v for v in vs if v.status in lifecycle.TRADING), vs[0] if vs else None)
        out.append(
            {
                "strategy_id": strat.id,
                "horizon": meta(strat).horizon,
                "timeframe": strat.timeframe,
                "rules": (type(strat).__doc__ or "").strip().split("\n\n")[0][:300],
                "params": [
                    {"name": p.name, "lo": str(p.lo), "hi": str(p.hi), "step": str(p.step),
                     "default": str(p.default), "note": p.note[:80]}
                    for p in strat.params
                ],
                "current_version": live.version if live else None,
                "current_status": live.status if live else "untested",
                "tested": [
                    {
                        "version": v.version,
                        "status": v.status,
                        "params": v.params,
                        "in_sample": _stats((v.metrics or {}).get("in_sample") or {}),
                        "out_of_sample": _stats((v.metrics or {}).get("out_of_sample") or {}),
                        "failed_gates": list((v.metrics or {}).get("gate_reasons") or [])[:4],
                    }
                    for v in vs[:MAX_OLD_VERSIONS]
                ],
            }
        )  # fmt: skip
    return out


def _candidates(rows: Sequence[db.AgentCandidate]) -> list[dict[str, Any]]:
    return [
        {
            "candidate_id": r.id,
            "symbol": r.symbol,
            "strategy_id": r.strategy_id,
            "version": r.strategy_version,
            "version_status": r.version_status,
            "horizon": r.horizon,
            "side": r.side,
            "entry": r.candidate.get("entry"),
            "stop_loss": r.candidate.get("stop_loss"),
            "targets": [t.get("price") for t in r.candidate.get("targets", [])],
            "reasons": list(r.reasons)[:5],
        }
        for r in rows
    ]


# -- per agent ----------------------------------------------------------------------------------
def _news(s: Session, p: Pack, cfg: ResearchCfg, now: datetime) -> None:
    since = min(nq.last_india_close(now), now - timedelta(hours=24))
    rows = nq.latest_news(s, min_impact=Impact.MEDIUM, since=since, until=now, limit=cfg.news_items)
    for n in rows:
        # news tags carry the exchange ("NSE:SBIN"); votes and candidates use the plain symbol
        names = [x.rpartition(":")[2] for x in n.symbols[:5]]
        p.add("news", ",".join(names) or "MARKET", f"{n.source} (tier {n.tier})",
              n.published_at.isoformat(),
              {"news_id": n.id, "title": n.title[:240], "impact": n.impact,
               "categories": list(n.categories)[:4], "sectors": list(n.sectors)[:4]})  # fmt: skip
    if not rows:
        p.missing.append("no medium or high impact news since the last close")
    events = nq.upcoming_events(s, days=7, min_impact=Impact.HIGH, now=now)
    if events:
        p.add("calendar", "MARKET", "economic calendar", now.isoformat(),
              [{"at": e.scheduled_at.isoformat(), "title": e.title[:160], "country": e.country}
               for e in events[:10]])  # fmt: skip
    down = [h.key for h in nq.source_health(s) if h.enabled and h.consecutive_failures]
    if down:
        p.missing.append(f"news sources failing now: {', '.join(down[:8])}")


def _options(s: Session, p: Pack, sp: Specialists) -> None:
    for u in UNDERLYINGS:
        r = options.run(sp.request(u), option_chain(s, u, sp.now), sp.cfg)
        if r.facts:
            p.specialist(r, sp.now.isoformat())
        else:
            p.missing.append(f"{u}: {'; '.join(r.missing_data) or r.status}")
        if _series(sp.data, u, sp.now) is not None:
            p.specialist(sp.tech(u), sp.day)
    vix = sp.data.index.get("INDIAVIX") or ()
    if len(vix) >= 60:
        year = [b.close for b in vix[-252:]]
        pct = 100 * sum(1 for x in year if x <= year[-1]) // len(year)
        p.add("volatility", "INDIAVIX", "daily bars (Angel One)", ist_day(vix[-1]),
              {"close": str(year[-1]), "one_year_percentile": pct})  # fmt: skip
    else:
        p.missing.append("India VIX history is not loaded")


def _limit(pack: dict[str, Any], cap: int) -> dict[str, Any]:
    """Drop the last evidence items until the pack fits, and say so."""
    dropped = 0
    while len(pack["evidence"]) > 1 and len(json.dumps(pack, default=str)) > cap:
        pack["evidence"].pop()
        dropped += 1
    if dropped:
        pack["missing"].append(f"{dropped} lower-ranked evidence items left out (size limit)")
    return pack


def build(
    s: Session,
    agent: str,
    run_id: str,
    sp: Specialists,
    mkt: Market,
    cfg: ResearchCfg,
) -> dict[str, Any]:
    rows = list(
        s.scalars(
            select(db.AgentCandidate)
            .where(db.AgentCandidate.run_id == run_id, db.AgentCandidate.agent == agent)
            .order_by(db.AgentCandidate.created_at)
        )
    )
    mine = list(dict.fromkeys(r.symbol for r in rows))
    p, n = Pack(), cfg.shortlist
    if agent == "news-trader":
        _news(s, p, cfg, sp.now)
        for sym in mine[:n]:
            p.specialist(sp.tech(sym), sp.day)
    elif agent == "technical-trader":
        for sym in _unique(mine, by_momentum(sp.data, sp.day), n):
            p.specialist(sp.tech(sym), sp.day)
    elif agent == "fundamental-trader":
        for sym in _unique(mine, sp.by_fundamentals(), n):
            p.specialist(sp.fund(sym), sp.day)
    elif agent == "fundtech-trader":
        pool = _unique(mine, sp.by_fundamentals(), FUNDTECH_POOL)
        got = [fundtech.run(sp.request(x), sp.fund(x), sp.tech(x), sp.cfg) for x in pool]
        got.sort(key=lambda r: (r.instrument not in mine, -(r.ranking_score or Decimal(0))))
        for r in got[:n]:
            p.specialist(r, sp.day)
    elif agent == "option-trader":
        _options(s, p, sp)
    else:
        raise ValueError(f"no evidence rule for {agent}")
    if not p.items:
        p.missing.append(f"no evidence with data up to {mkt.session_day}")
    reg = store.latest_snapshot(s, "regime", run_id)
    news = store.latest_snapshot(s, "news_check", run_id)
    if reg is None:
        p.missing.append("market regime could not be computed")
    return _limit(
        {
            "agent": agent,
            "now": sp.now.isoformat(),
            "market_phase": mkt.phase,
            "daily_data_up_to": mkt.session_day.isoformat(),
            "calendar_note": mkt.calendar_note,
            "regime": {k: v for k, v in reg.payload.items() if not isinstance(v, dict)}
            if reg
            else None,
            "event_mode": str(news.payload.get("event_mode", "unknown")) if news else "unknown",
            "evidence": p.items,
            "candidates": _candidates(rows),
            "strategies": strategies(s, agent),
            "missing": p.missing,
            "note": NOTE,
        },
        cfg.max_evidence_chars,
    )

"""Replay a past trading day through the live agent pipeline (dry runs, PLAN Phase 6).

Same strategy code and the same look-ahead-safe ``Context`` as the backtest engine (daily bars up
to the decision, 1-minute bars cut at each strategy's decide time). Offline: no broker calls.
Option premiums come from the backtest's synthetic pricer (Black-Scholes on India VIX) and are
labelled ``synthetic`` — the live run prices from the broker's quotes instead.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from retcom_market.agents.service import SourceResult
from retcom_market.md.settings import MdSettings
from retcom_market.strategies import data as sdata
from retcom_market.strategies import engine, live, synth
from retcom_market.strategies import livesource as ls
from retcom_market.strategies.base import Signal, Strategy

IST = ZoneInfo("Asia/Kolkata")
SESSIONS = {"intraday": time(9, 46), "daily": time(21, 15)}  # = the systemd timers


class ReplaySource:
    def __init__(self, day: date) -> None:
        self.day = day
        st = MdSettings()
        if st.database_url is None:
            raise LookupError("DATABASE_URL is not set (stock-market/.env)")
        self.eng: Any = create_engine(st.database_url.get_secret_value(), pool_pre_ping=True)
        self.data = sdata.build(
            self.eng,
            st.data_dir(),
            day,
            day,
            with_minute=True,
            lots=ls.lots(self.eng),
            legacy_zero=sdata.LIVE_LEGACY_ZERO,
        )

    def run(self, strat: Strategy, params: Mapping[str, Decimal]) -> SourceResult:
        intraday = strat.timeframe == "1m"
        decide = datetime.combine(self.day, strat.decide_at, IST)
        if not intraday:
            decide = datetime.combine(self.day, time(15, 45), IST)
        try:
            ctx = engine._context(strat, self.data, self.day, decide, intraday)
            sigs = strat.signals(ctx, params)
        except Exception as e:  # data problems are reported per strategy, never crash the run
            return SourceResult(None, skipped=f"data: {type(e).__name__}")
        coverage = {
            "replay_day": self.day.isoformat(),
            "news_mode": ctx.news_mode,
            "fundamentals_mode": ctx.fundamentals_mode,
            "fundamentals_symbols": len(ctx.fundamentals),
            "symbols": len(ctx.bars),
            "synthetic_options": "options" in strat.needs,
        }
        if "options" in strat.needs:
            return SourceResult(ctx.asof, list(sigs), self._opt(strat, ctx), coverage)
        return SourceResult(
            ctx.asof, list(sigs), ls.to_candidate(self.eng, self.data, strat, ctx, {}), coverage
        )

    def _opt(self, strat: Strategy, ctx: Any) -> Any:
        def build(sig: Signal, snap: str) -> dict[str, Any]:
            m = [b for b in self.data.minute(sig.symbol, self.day) if b.ts < ctx.asof]
            spot = m[-1].close if m else ctx.index[sig.symbol][-1].close
            vix = ctx.index["INDIAVIX"]
            base = ctx.day + timedelta(days=1) if strat.timeframe == "1d" else ctx.day
            exp = live.listed_expiry(
                self.eng, sig.symbol, synth.weekly_expiry(base) - timedelta(days=2)
            )
            if exp is None:
                raise ValueError("no listed expiry")
            chain = live.option_rows(self.eng, sig.symbol, exp)
            step = synth.STRIKE_STEP[sig.symbol]
            k0 = synth.atm(spot, step)
            years = synth.years_between(ctx.asof, exp)
            iv = synth.iv_on(vix, ctx.day)
            ltp: dict[str, Decimal] = {}
            for _, kind, off, _ in sig.legs:
                row = chain.get((k0 + off * step, kind))
                if row is not None:
                    ltp[row.token] = synth.price(spot, k0 + off * step, kind, years, iv, off)
            cand: dict[str, Any] = live.option_candidate(
                strat, sig, spot, vix[-1].close, chain, ltp, snap, ctx.asof
            )
            return cand

        return build


def dry_run(s: Session, day: date) -> dict[str, Any]:
    """Pre-market context → intraday session → EOD session for ``day``, all 5 traders + leader
    consensus + risk, written to the advisor DB in ``s`` (use a scratch DB for dry runs)."""
    from retcom_market.agents.cli import run_code_only

    src = ReplaySource(day)
    out: dict[str, Any] = {"day": day.isoformat()}
    for when, at in SESSIONS.items():
        now = datetime.combine(day, at, IST)
        out[when] = run_code_only(s, when, force=True, src=src, now=now)
    return out

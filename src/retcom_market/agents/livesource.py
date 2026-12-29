"""Live signal source for ``advisor agents scan`` / ``agents run``: today's market data through the
same strategy code that is backtested (strategies.livesource). Read-only: market data in, signals
out. Nothing here can reach a broker order endpoint."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

from retcom_market.agents.service import SourceResult
from retcom_market.md.settings import MdSettings
from retcom_market.specialists.inputs import unadjusted_jump
from retcom_market.strategies import data as sdata
from retcom_market.strategies import livesource as ls
from retcom_market.strategies.base import Strategy
from retcom_market.strategies.engine import Dataset

IST = ZoneInfo("Asia/Kolkata")


def drop_mixed_scale(data: Any) -> list[str]:
    """Take out shares whose last year mixes prices from before and after a split: every signal
    on them would be false. ``md repair`` fixes the files at night."""
    bad = sorted(k for k, bars in data.daily.items() if unadjusted_jump(bars) is not None)
    for k in bad:
        del data.daily[k]
    return bad


class LiveSource:
    def __init__(self, today: date | None = None) -> None:
        self.today = today or datetime.now(IST).date()
        self._eng: Any = None
        self._data: Any = None
        self.mixed_scale: list[str] = []
        self._live: dict[str, Any] = {}  # quotes and minute bars shared by this scan

    def _ensure(self) -> tuple[Any, Any]:
        if self._eng is None:
            st = MdSettings()
            if st.database_url is None:
                raise LookupError("DATABASE_URL is not set (stock-market/.env)")
            # No pool: the job worker makes one of these per scan and must not keep connections.
            self._eng = create_engine(st.database_url.get_secret_value(), poolclass=NullPool)
            self._data = sdata.build(
                self._eng,
                st.data_dir(),
                self.today,
                self.today,
                lots=ls.lots(self._eng),
                legacy_zero=sdata.LIVE_LEGACY_ZERO,
            )
            self.mixed_scale = drop_mixed_scale(self._data)
        return self._eng, self._data

    def dataset(self) -> Dataset:
        """The loaded market data (research sessions build agent evidence from it)."""
        data: Dataset = self._ensure()[1]
        return data

    def run(self, strat: Strategy, params: Mapping[str, Decimal]) -> SourceResult:
        try:
            eng, data = self._ensure()
            ctx, extra = ls.live_context(eng, data, strat, self.today, dict(params), self._live)
        except Exception as e:  # data problems are reported per strategy, never crash the run
            return SourceResult(None, skipped=f"data: {type(e).__name__}")
        if ctx is None:
            return SourceResult(None, skipped=str(extra.get("why", "no data")))
        sigs = strat.signals(ctx, params)
        coverage = {
            "news_mode": ctx.news_mode,
            "fundamentals_mode": ctx.fundamentals_mode,
            "fundamentals_symbols": len(ctx.fundamentals),
            "symbols": len(ctx.bars),
            "mixed_price_scale": self.mixed_scale,
            "no_minute_data": sorted(self._live.get("missing", ())),
            "synthetic_options": "options" in strat.needs,
        }
        return SourceResult(
            ctx.asof, list(sigs), ls.to_candidate(eng, data, strat, ctx, extra), coverage
        )

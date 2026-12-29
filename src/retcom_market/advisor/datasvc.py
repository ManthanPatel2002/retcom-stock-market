"""Data service: cached daily histories (one download per kind per ~4 h; polite) and summaries.

Indian stocks and indices (kinds in ``ANGEL_KINDS``) come from Angel One SmartAPI when its
credentials are set; global cues (and the no-credentials fallback) come from Yahoo. The cache
records the source, so a report can say where its numbers came from."""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Mapping
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from retcom_market.advisor.data import market as mk
from retcom_market.advisor.indicators import Bar
from retcom_market.advisor.settings import get_settings

log = logging.getLogger("retcom.advisor.datasvc")
TTL_S = 4 * 3600
FALLBACK_TTL_S = 30 * 60  # data from the second source: try the first one again soon
MIN_FILLED = 0.8  # share of symbols that must have bars, or the download counts as failed
ANGEL_KINDS = frozenset({"universe", "index"})


def angel_fetcher() -> Any | None:
    """An Angel One history fetcher if credentials + DB are configured, else None."""
    from retcom_market.md.settings import MdSettings

    ms = MdSettings()
    if not ms.has_angel_credentials() or ms.database_url is None:
        return None
    from sqlalchemy import create_engine

    from retcom_market.advisor.data.angel import AngelHistory
    from retcom_market.md.ratelimit import MemoryLimiter
    from retcom_market.md.smartapi import SmartApiClient

    eng = create_engine(ms.database_url.get_secret_value(), pool_pre_ping=True)
    return AngelHistory(eng, lambda: SmartApiClient(ms, limiter=MemoryLimiter()))


def source_of(kind: str) -> str:
    p = _cache_path(kind)
    if not p.exists():
        return "none"
    return str(json.loads(p.read_text()).get("source", "yahoo"))


def _cache_path(kind: str) -> Path:
    d = get_settings().advisor_data_dir / "cache"
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{kind}.json"


def _dump(hist: Mapping[str, mk.History]) -> dict[str, Any]:
    return {
        k: {
            "ticker": h.ticker,
            "dropped": h.dropped,
            "errors": h.errors,
            "bars": [
                [b.ts.isoformat(), str(b.open), str(b.high), str(b.low), str(b.close), b.volume]
                for b in h.bars
            ],
        }
        for k, h in hist.items()
    }


def _load(raw: dict[str, Any]) -> dict[str, mk.History]:
    out = {}
    for k, v in raw.items():
        bars = [
            Bar(
                datetime.fromisoformat(r[0]),
                Decimal(r[1]),
                Decimal(r[2]),
                Decimal(r[3]),
                Decimal(r[4]),
                int(r[5]),
            )
            for r in v["bars"]
        ]
        out[k] = mk.History(k, v["ticker"], bars, int(v["dropped"]), list(v["errors"]))
    return out


def filled(hist: Mapping[str, mk.History]) -> float:
    return sum(bool(h.bars) for h in hist.values()) / len(hist) if hist else 0.0


def histories(
    kind: str, tickers: Mapping[str, str], period: str = "2y", fetcher: Any | None = None
) -> tuple[dict[str, mk.History], datetime]:
    source = "custom"
    if fetcher is None:
        fetcher = angel_fetcher() if kind in ANGEL_KINDS else None
        source = "angel" if fetcher is not None else "yahoo"
        fetcher = fetcher or mk.YahooDaily()
    p = _cache_path(kind)
    if p.exists() and (age := time.time() - p.stat().st_mtime) < TTL_S:
        raw = json.loads(p.read_text())
        same = raw.get("source", "yahoo") == source
        second = raw.get("fallback_for") == source and age < FALLBACK_TTL_S
        if set(raw["data"]) == set(tickers) and (same or second):
            old = _load(raw["data"])
            if filled(old) >= MIN_FILLED:
                return old, datetime.fromisoformat(raw["fetched_at"])
    fetched = datetime.now(UTC)
    hist = fetcher.histories(tickers, period=period)
    extra: dict[str, str] = {}
    if source == "angel" and filled(hist) < MIN_FILLED:  # broker busy: never mix two sources
        other = mk.YahooDaily().histories(tickers, period=period)
        if filled(other) > filled(hist):
            log.warning("%s: broker gave %.0f%%, using yahoo", kind, filled(hist) * 100)
            hist, source, extra = other, "yahoo", {"fallback_for": "angel"}
    if filled(hist) < MIN_FILLED:
        return hist, fetched  # a failed download is not kept: the next run asks again
    p.write_text(
        json.dumps(
            {"fetched_at": fetched.isoformat(), "source": source, **extra, "data": _dump(hist)}
        )
    )
    return hist, fetched


def cues(
    hist: Mapping[str, mk.History], groups: Mapping[str, tuple[str, str]], now: datetime
) -> dict[str, Any]:
    rows = {}
    for key, (_t, grp) in groups.items():
        h = hist.get(key)
        last = h.last if h else None

        def s(x: Decimal | None) -> str | None:
            return None if x is None else str(x.quantize(Decimal("0.01")))

        rows[key] = {
            "group": grp,
            "close": s(last.close) if last else None,
            "chg_1d_pct": s(mk.change_pct(h.bars, 1)) if h else None,
            "chg_5d_pct": s(mk.change_pct(h.bars, 5)) if h else None,
            "bar_date": last.ts.date().isoformat() if last else None,
            "age_hours": int((now - last.ts).total_seconds() // 3600) if last else None,
            "errors": h.errors if h else ["missing"],
        }
    return rows

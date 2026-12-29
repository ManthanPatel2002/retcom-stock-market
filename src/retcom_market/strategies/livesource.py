"""Live inputs for the strategy templates: today's context, candidate builders, lot sizes.

Shared by ``python -m retcom_market.strategies scan`` (legacy timer) and ``advisor agents scan``
(multi-agent, docs/agents/ARCHITECTURE.md §2.2). Moved here unchanged from ``__main__``.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any

from retcom_market.strategies import engine


def live_context(
    eng: Any,
    data: Any,
    strat: Any,
    today: date,
    params: dict[str, Any],
    cache: dict[str, Any] | None = None,
) -> tuple[Any, dict[str, Any]]:
    from zoneinfo import ZoneInfo

    from retcom_market.md.__main__ import _client, _redis
    from retcom_market.md.settings import get_settings
    from retcom_market.strategies import live

    ist = ZoneInfo("Asia/Kolkata")
    nifty = data.index.get("NIFTY", ())
    last = engine.ist_day(nifty[-1]) if nifty else None
    if strat.timeframe == "1d":
        if last != today:
            return None, {"why": f"daily bars end {last}, not {today}: run md bulk first"}
        return live.daily_context(data, strat, today), {}
    decide = datetime.combine(today, strat.decide_at, ist).astimezone(UTC)
    if datetime.now(UTC) < decide:
        return None, {"why": f"too early: decides at {strat.decide_at} IST"}
    if last is None or (today - last).days > 4:
        return None, {"why": f"daily bars end {last}: history stale"}

    def want(opens: dict[str, Any]) -> list[str]:
        if strat.style == "options_intraday":
            return ["NIFTY"]
        gap = params.get("gap_min", 0)
        out = []
        for sym, op in opens.items():
            prev = data.daily.get(sym)
            if prev and abs((op / prev[-1].close - 1) * 100) >= gap:
                out.append(sym)
        return out[:25]

    async def fetch() -> Any:
        # Redis limiter: one request budget with the live feed and the other jobs (ratelimit.py).
        redis = _redis(get_settings())
        c = _client(get_settings(), redis)
        try:
            await c.login()
            names = ["NIFTY"] if strat.style == "options_intraday" else list(data.daily)
            return await live.intraday_inputs(c, eng, names, today, decide, want, cache)
        finally:
            await c.close()
            await redis.aclose()

    opens, minutes = live.run_async(fetch())
    news = (
        live.recent_company_news(eng, decide - timedelta(hours=18)) if "news" in strat.needs else []
    )
    ctx = live.intraday_context(data, strat, today, decide, opens, minutes, news)
    return ctx, {"minutes": minutes}


def to_candidate(eng: Any, data: Any, strat: Any, ctx: Any, extra: dict[str, Any]) -> Any:
    from retcom_market.strategies import live, synth

    if not strat.needs & {"options"}:

        def eq(sig: Any, snap: str) -> dict[str, Any]:
            return live.equity_candidate(
                strat,
                sig,
                ctx.bars.get(sig.symbol, ()),
                snap,
                ctx.asof,
                ctx.sectors.get(sig.symbol, ""),
            )

        return eq

    def opt(sig: Any, snap: str) -> dict[str, Any]:
        from retcom_market.md.__main__ import _client
        from retcom_market.md.settings import get_settings

        m = extra.get("minutes", {}).get(sig.symbol)
        spot = m[-1].close if m else ctx.index[sig.symbol][-1].close
        vix = ctx.index["INDIAVIX"][-1].close
        base = ctx.day + timedelta(days=1) if strat.timeframe == "1d" else ctx.day
        exp = live.listed_expiry(eng, sig.symbol, synth.weekly_expiry(base) - timedelta(days=2))
        if exp is None:
            raise ValueError("no listed expiry")
        chain = live.option_rows(eng, sig.symbol, exp)
        step = synth.STRIKE_STEP[sig.symbol]
        k0 = synth.atm(spot, step)
        toks = [
            chain[(k0 + off * step, kind)].token
            for _, kind, off, _ in sig.legs
            if (k0 + off * step, kind) in chain
        ]

        async def q() -> dict[str, Any]:
            c = _client(get_settings())
            try:
                await c.login()
                qs = await c.quotes("FULL", {"NFO": toks})
                return {x.symbolToken: x.ltp for x in qs}
            finally:
                await c.close()

        ltp = live.run_async(q()) if toks else {}
        return live.option_candidate(strat, sig, spot, vix, chain, ltp, snap, ctx.asof)

    return opt


def lots(eng: Any) -> dict[str, int]:
    """Current option lot sizes from the instrument master ([Changes often]; used for ₹ only)."""
    from sqlalchemy import select

    from retcom_market.md import db as mdb

    i = mdb.Instrument
    out: dict[str, int] = {}
    with eng.connect() as c:
        rows = c.execute(
            select(i.underlying, i.lot_size).where(
                i.active, i.kind.in_(("CE", "PE")), i.exchange == "NFO", i.is_index_underlying
            )
        ).all()
    for u, lot in rows:
        out.setdefault(str(u), int(lot))
    return out

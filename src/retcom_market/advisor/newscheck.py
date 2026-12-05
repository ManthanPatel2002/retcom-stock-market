"""NEWS-CHECK workflow data step (knowledge/news/NEWS-CHECK-WORKFLOW.md steps 1-3, 5).

Reuses the existing news sync (``retcom_market.news.query``). If the news DB is not configured,
falls back to the checked-in calendar and marks news as unavailable (event mode -> caution).
Event mode rules [Strategy, from the workflow + intraday-playbook event_state]:
- no_new_trades: intraday scope and a HIGH India/US event within the next 60 minutes.
- caution (size x 0.5): any HIGH event inside the holding window, >= 3 HIGH news items since the
  last close, or the news feed unavailable/stale.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from retcom_market.news.config import load_manual_calendar
from retcom_market.news.settings import get_settings as news_settings

IST = ZoneInfo("Asia/Kolkata")
WINDOW_DAYS = {"intraday": 1, "swing": 20, "long_term": 30, "weekly_expiry": 7, "market": 1}


def _fmt(at: datetime) -> str:
    return at.astimezone(IST).strftime("%a %d %b %H:%M IST")


def check(
    scope: str, symbols: Sequence[str], now: datetime, window_days: int | None = None
) -> dict[str, Any]:
    days = window_days or WINDOW_DAYS.get(scope, 1)
    end = now + timedelta(days=days)
    out: dict[str, Any] = {
        "scope": scope,
        "window_days": days,
        "as_of": now.isoformat(),
        "events_in_window": [],
        "high_impact": [],
        "symbol_news": {},
        "sources_down": [],
        "news_feed": "unavailable",
    }
    events: list[tuple[datetime, str, str, str]] = []  # (at, impact, country, title)
    url = news_settings().database_url
    if url is not None:
        from retcom_market.news import db as ndb
        from retcom_market.news import query
        from retcom_market.news.models import Impact

        eng = ndb.make_engine(url.get_secret_value())
        try:
            with ndb.make_session_factory(eng)() as s:
                dg = query.overnight_digest(s, now=now)
                out["high_impact"] = [
                    f"[{n.source}] {n.title} ({_fmt(n.published_at)}) #news{n.id}"
                    for n in dg.high[:15]
                ]
                for ev in query.upcoming_events(
                    s, days=max(days, 1), min_impact=Impact.MEDIUM, now=now
                ):
                    events.append((ev.scheduled_at, ev.impact, ev.country, ev.title))
                for sym in symbols:
                    items = query.latest_news(
                        s, symbol=sym, since=now - timedelta(days=3), limit=10
                    )
                    out["symbol_news"][sym] = [
                        f"[{n.source} t{n.tier}] {n.title} #news{n.id}" for n in items
                    ]
                down = [
                    h.key for h in query.source_health(s) if h.enabled and h.consecutive_failures
                ]
                out["sources_down"] = down
                out["news_feed"] = "ok"
        except Exception as exc:  # DB down: degrade, never invent news
            out["news_feed"] = f"error:{type(exc).__name__}"
        finally:
            eng.dispose()
    if out["news_feed"] != "ok":
        for cal in load_manual_calendar():
            imp = str(cal.impact.value)
            if now <= cal.scheduled_at <= end and imp in ("high", "medium"):
                events.append((cal.scheduled_at, imp, cal.country, cal.title))
        out["sources_down"].append("news_db_unavailable (calendar from checked-in file only)")
    events.sort()
    out["events_in_window"] = [
        f"{_fmt(a)} [{i.upper()} {c}] {t}" for a, i, c, t in events if a <= end
    ]
    high_soon = any(
        i == "high" and now <= a <= now + timedelta(minutes=60) for a, i, _, _ in events
    )
    high_window = any(i == "high" and now <= a <= end for a, i, _, _ in events)
    if scope == "intraday" and high_soon:
        mode = "no_new_trades"
    elif high_window or len(out["high_impact"]) >= 3 or out["news_feed"] != "ok":
        mode = "caution"
    else:
        mode = "normal"
    out["event_mode"] = mode
    return out

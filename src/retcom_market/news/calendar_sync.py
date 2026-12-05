"""Economic calendar: BLS ICS schedule, hand-maintained events, BLS API actual values.

Release-to-period lags and series follow knowledge/news/economic-calendar.md.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from icalendar import Calendar
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from retcom_market.news.http import Fetcher, FetchError
from retcom_market.news.models import CalendarEventIn, Category, EventStatus, Impact

log = logging.getLogger("retcom.news.calendar")
NEW_YORK = ZoneInfo("America/New_York")
BLS_SCHEDULE_URL = "https://www.bls.gov/schedule/news_release/"
ONE_DP = Decimal("0.1")


@dataclass(frozen=True, slots=True)
class BlsRelease:
    event_key: str
    title: str
    category: Category
    impact: Impact
    lag_months: int
    unit: str | None


# BLS ICS SUMMARY → our event. Releases not listed here are ignored.
BLS_RELEASES: dict[str, BlsRelease] = {
    "Consumer Price Index": BlsRelease(
        "US_CPI", "US CPI", Category.INFLATION, Impact.HIGH, 1, "% m/m"
    ),
    "Employment Situation": BlsRelease(
        "US_NFP", "US jobs report (nonfarm payrolls)", Category.JOBS, Impact.HIGH, 1, "k jobs"
    ),
    "Producer Price Index": BlsRelease(
        "US_PPI", "US PPI", Category.INFLATION, Impact.MEDIUM, 1, "% m/m"
    ),
    "Job Openings and Labor Turnover Survey": BlsRelease(
        "US_JOLTS", "US JOLTS job openings", Category.JOBS, Impact.MEDIUM, 2, None
    ),
    "Employment Cost Index": BlsRelease(
        "US_ECI", "US Employment Cost Index", Category.INFLATION, Impact.MEDIUM, 3, None
    ),
    "Real Earnings": BlsRelease(
        "US_REAL_EARNINGS", "US real earnings", Category.INFLATION, Impact.LOW, 1, None
    ),
    "U.S. Import and Export Price Indexes": BlsRelease(
        "US_IMPORT_PRICES", "US import/export prices", Category.INFLATION, Impact.LOW, 1, None
    ),
    "Productivity and Costs": BlsRelease(
        "US_PRODUCTIVITY", "US productivity and costs", Category.GROWTH, Impact.LOW, 3, None
    ),
}


def _period(release_day: date, lag_months: int) -> str:
    month = release_day.month - lag_months
    year = release_day.year
    while month <= 0:
        month += 12
        year -= 1
    return f"{year:04d}-{month:02d}"


def _as_new_york(value: object) -> datetime | None:
    if not isinstance(value, datetime):
        return None  # all-day entries are not release times
    # BLS uses a custom TZID ("US-Eastern"); the wall-clock time is New York time.
    return value.replace(tzinfo=None).replace(tzinfo=NEW_YORK)


def parse_bls_ics(body: bytes, now: datetime, horizon_days: int = 400) -> list[CalendarEventIn]:
    cal = Calendar.from_ical(body)
    start, end = now - timedelta(days=7), now + timedelta(days=horizon_days)
    out: dict[tuple[str, datetime], CalendarEventIn] = {}
    for comp in cal.walk("VEVENT"):
        summary = str(comp.get("SUMMARY", "")).strip()
        release = BLS_RELEASES.get(summary)
        dtstart = comp.get("DTSTART")
        if release is None or dtstart is None:
            continue
        local = _as_new_york(dtstart.dt)
        if local is None:
            continue
        when = local.astimezone(UTC)
        if not start <= when <= end:
            continue
        period = _period(local.date(), release.lag_months)
        out[(release.event_key, when)] = CalendarEventIn(
            event_key=release.event_key,
            title=f"{release.title} ({period})",
            country="US",
            category=release.category,
            impact=release.impact,
            scheduled_at=when,
            status=EventStatus.SCHEDULED,
            source="bls_ics",
            source_url=BLS_SCHEDULE_URL,
            period=period,
            unit=release.unit,
        )
    return sorted(out.values(), key=lambda e: e.scheduled_at)


# ---------- BLS API v2: actual values ----------

Calc = Literal["mom_pct", "diff"]


@dataclass(frozen=True, slots=True)
class SeriesRule:
    series_id: str
    calc: Calc


ACTUAL_SERIES: dict[str, SeriesRule] = {
    "US_CPI": SeriesRule("CUSR0000SA0", "mom_pct"),  # CPI-U all items, SA
    "US_NFP": SeriesRule("CES0000000001", "diff"),  # total nonfarm employment, SA, thousands
    "US_PPI": SeriesRule("WPSFD4", "mom_pct"),  # PPI final demand, SA
}


class _BlsPoint(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)
    year: Annotated[str, Field(pattern=r"^\d{4}$")]
    period: Annotated[str, Field(pattern=r"^M(0[1-9]|1[0-3])$")]
    value: Annotated[str, Field(max_length=32)]


class _BlsSeries(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)
    seriesID: Annotated[str, Field(max_length=40)]
    data: tuple[_BlsPoint, ...]


class _BlsResults(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)
    series: tuple[_BlsSeries, ...]


class BlsResponse(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)
    status: str
    Results: _BlsResults | None = None


def monthly_values(series: _BlsSeries) -> dict[str, Decimal]:
    """'YYYY-MM' → value; skips M13 (annual average) and non-numeric values."""
    out: dict[str, Decimal] = {}
    for p in series.data:
        if p.period == "M13":
            continue
        try:
            out[f"{p.year}-{p.period[1:]}"] = Decimal(p.value)
        except InvalidOperation:
            continue
    return out


def _prev_month(period: str) -> str:
    y, m = (int(x) for x in period.split("-"))
    return f"{y - 1:04d}-12" if m == 1 else f"{y:04d}-{m - 1:02d}"


def compute(values: dict[str, Decimal], period: str, calc: Calc) -> Decimal | None:
    cur, prev = values.get(period), values.get(_prev_month(period))
    if cur is None or prev is None:
        return None
    if calc == "diff":
        return (cur - prev).quantize(ONE_DP, rounding=ROUND_HALF_UP)
    if prev == 0:
        return None
    return ((cur / prev - 1) * 100).quantize(ONE_DP, rounding=ROUND_HALF_UP)


@dataclass(frozen=True, slots=True)
class ActualUpdate:
    event_id: int
    actual: Decimal
    previous: Decimal | None


def actuals_from_response(
    body: bytes, pending: Sequence[tuple[int, str, datetime, str | None]]
) -> list[ActualUpdate]:
    try:
        resp = BlsResponse.model_validate(json.loads(body))
    except (ValueError, ValidationError) as exc:
        raise FetchError("bls_api_invalid") from exc
    if resp.status != "REQUEST_SUCCEEDED" or resp.Results is None:
        raise FetchError("bls_api_status")
    by_series = {s.seriesID: monthly_values(s) for s in resp.Results.series}
    updates: list[ActualUpdate] = []
    for event_id, key, _when, period in pending:
        rule = ACTUAL_SERIES.get(key)
        if rule is None or period is None or rule.series_id not in by_series:
            continue
        values = by_series[rule.series_id]
        actual = compute(values, period, rule.calc)
        if actual is not None:
            updates.append(
                ActualUpdate(event_id, actual, compute(values, _prev_month(period), rule.calc))
            )
    return updates


async def fetch_bls_actuals(
    fetcher: Fetcher,
    api_url: str,
    pending: Sequence[tuple[int, str, datetime, str | None]],
    api_key: str | None,
) -> list[ActualUpdate]:
    keys = {key for _, key, _, _ in pending if key in ACTUAL_SERIES}
    if not keys:
        return []
    years = [int(p[:4]) for _, _, _, p in pending if p]
    payload: dict[str, object] = {
        "seriesid": sorted({ACTUAL_SERIES[k].series_id for k in keys}),
        "startyear": str(min(years) - 1),
        "endyear": str(max(years)),
    }
    if api_key:
        payload["registrationkey"] = api_key
    body = await fetcher.post_json(api_url, payload)
    return actuals_from_response(body, pending)

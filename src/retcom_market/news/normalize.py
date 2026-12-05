"""Turn validated raw entries into clean ``NewsItem`` objects (plain text, canonical URL, UTC)."""

from __future__ import annotations

import hashlib
import html
import re
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from zoneinfo import ZoneInfo

import nh3

from retcom_market.news.config import SourceConfig
from retcom_market.news.connectors.base import RawEntry
from retcom_market.news.models import NewsItem

TITLE_MAX = 500
SUMMARY_MAX = 2000
_WS = re.compile(r"\s+")
_TRACKING_PARAMS = re.compile(r"^(utm_[a-z_]+|fbclid|gclid|mc_cid|mc_eid|ref|ito|from|src)$", re.I)
_DATE_ONLY_FORMATS = ("%d %b, %Y %z", "%d %b %Y %z", "%Y-%m-%d")
_OLDEST_ALLOWED = datetime(2000, 1, 1, tzinfo=UTC)
_FUTURE_TOLERANCE = timedelta(hours=1)


class NormalizeError(ValueError):
    pass


def to_plain_text(fragment: str, max_len: int) -> str:
    """Strip every HTML tag (script/style contents dropped), unescape entities, squash spaces."""
    cleaned = nh3.clean(fragment, tags=set(), attributes={}, strip_comments=True)
    text = _WS.sub(" ", html.unescape(cleaned)).strip()
    if len(text) > max_len:
        text = text[: max_len - 1].rstrip() + "…"
    return text


def canonical_url(url: str) -> str:
    parts = urlsplit(url.strip())
    if parts.scheme.lower() not in {"http", "https"} or not parts.hostname:
        raise NormalizeError("bad_url")
    query = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=True)
        if not _TRACKING_PARAMS.match(k)
    ]
    netloc = parts.hostname.lower() + (f":{parts.port}" if parts.port else "")
    return urlunsplit((parts.scheme.lower(), netloc, parts.path or "/", urlencode(query), ""))


def url_hash(url: str) -> str:
    return hashlib.sha256(url.encode("utf-8")).hexdigest()


def parse_published(
    raw: str | None, naive_tz: ZoneInfo, fetched_at: datetime
) -> tuple[datetime, bool]:
    """Return (published UTC, estimated?). Missing, date-only or absurd dates are estimated."""
    if not raw:
        return fetched_at, True
    text = _WS.sub(" ", raw).strip()
    parsed: datetime | None = None
    date_only = False
    try:
        parsed = parsedate_to_datetime(text)
    except (TypeError, ValueError, IndexError):
        parsed = None
    if parsed is None:
        try:
            parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
            date_only = len(text) <= 10
        except ValueError:
            parsed = None
    if parsed is None:
        for fmt in _DATE_ONLY_FORMATS:
            try:
                parsed = datetime.strptime(text, fmt)
                date_only = True
                break
            except ValueError:
                continue
    if parsed is None:
        return fetched_at, True
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=naive_tz)
    published = parsed.astimezone(UTC)
    if date_only:
        # Only the day is known: use the first time we saw it, but never past that day's end.
        day_end = parsed.replace(hour=23, minute=59, second=59).astimezone(UTC)
        return min(fetched_at, day_end), True
    if published < _OLDEST_ALLOWED or published > fetched_at + _FUTURE_TOLERANCE:
        return fetched_at, True
    return published, False


def normalize(entry: RawEntry, source: SourceConfig, fetched_at: datetime) -> NewsItem:
    if fetched_at.tzinfo is None:
        raise NormalizeError("fetched_at must be aware")
    fetched_utc = fetched_at.astimezone(UTC)
    title = to_plain_text(entry.title, TITLE_MAX)
    if not title:
        raise NormalizeError("empty_title")
    url = canonical_url(entry.link)
    published, estimated = parse_published(
        entry.published_raw, ZoneInfo(source.naive_tz), fetched_utc
    )
    summary = to_plain_text(entry.summary_html, SUMMARY_MAX)
    if summary == title:
        summary = ""
    return NewsItem(
        source_key=source.key,
        external_id=entry.external_id,
        url=url,
        url_hash=url_hash(url),
        title=title,
        summary=summary,
        published_at=published,
        published_estimated=estimated,
        fetched_at=fetched_utc,
        region=source.region,
        tier=source.tier,
        raw_categories=tuple(to_plain_text(c, 200) for c in entry.raw_categories),
    )

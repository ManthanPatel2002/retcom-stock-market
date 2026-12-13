"""Number grounding: every number the advisor writes must come from tool or evidence data (or the
user's own message). Rounding to 0–2 decimals, % of a fraction and crore/lakh/thousand units
are accepted; anything else is "ungrounded" and the orchestrator retries once, then redacts.

Not checked (documented limitation): integers up to 31 without a unit (counts, dates, list
positions), indicator periods ("SMA 50", "20-day"), years, times, ISO dates and citation ids."""

from __future__ import annotations

import re
from collections.abc import Iterable
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

_SKIP = re.compile(
    r"\[E\d+\]"  # citation markers
    r"|\b(?:kb|news|doc|strategy|snap|bars1d|quote|chain|fund|regime|backtest|calc)"
    r":[^\s,;)\]]+"  # citation / snapshot ids
    r"|https?://\S+"
    r"|\b\d{4}-\d{2}-\d{2}(?:T[\d:.+Z-]+)?"  # ISO dates
    r"|\b\d{1,2}:\d{2}(?::\d{2})?\b"  # times
    r"|\b(?:SMA|EMA|DMA|RSI|ATR|ADX|MACD|MA)\s?\(?\d+(?:\s?,\s?\d+){0,2}\)?(?![.\d%])"
    r"|\b\d+[- ]?(?:day|days|week|weeks|month|months|year|years|yr|yrs|session|sessions|DMA|"
    r"EMA|SMA|min|mins|minute|minutes|hour|hours|bar|bars|quarter|quarters|Q)\b"
    r"|\b(?:19|20)\d{2}\b"  # years
    r"|\bFY\s?\d{2,4}\b|\bQ[1-4]\b",
    re.IGNORECASE,
)
_NUM = re.compile(
    r"(?<![\w.])(?P<neg>[-−])?(?P<rs>₹\s?|Rs\.?\s?|INR\s?)?"
    r"(?P<n>\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"\s?(?P<unit>%|crores?\b|cr\b|lakhs?\b|lacs?\b|k\b|x\b|×)?",
    re.IGNORECASE,
)
UNITS = {
    "crore": Decimal(10**7),
    "cr": Decimal(10**7),
    "lakh": Decimal(10**5),
    "lac": Decimal(10**5),
    "k": Decimal(10**3),
}


def _dec(v: Any) -> Decimal | None:
    if isinstance(v, bool):
        return None
    if isinstance(v, int | float | Decimal):
        try:
            d = Decimal(str(v))
        except InvalidOperation:
            return None
        return d if d.is_finite() else None
    if isinstance(v, str) and len(v) <= 40:
        try:
            d = Decimal(v.replace(",", "").strip())
        except InvalidOperation:
            return None
        return d if d.is_finite() else None
    return None


def allowed_numbers(payloads: Iterable[Any]) -> set[Decimal]:
    out: set[Decimal] = set()
    stack = list(payloads)
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            stack.extend(x.values())
        elif isinstance(x, list | tuple | set):
            stack.extend(x)
        else:
            d = _dec(x)
            if d is not None:
                out.add(abs(d))
            elif isinstance(x, str):
                out.update(abs(n) for n in numbers_in_free_text(x))
    return out


def numbers_in_free_text(s: str) -> list[Decimal]:
    """Numbers inside a data string (e.g. a fact label or a headline), for the allowed set."""
    return [d for m in _NUM.finditer(s[:2000]) if (d := _dec(m.group("n"))) is not None]


def _variants(a: Decimal) -> set[Decimal]:
    v = {a}
    for q in (Decimal(1), Decimal("0.1"), Decimal("0.01")):
        v.add(a.quantize(q, ROUND_HALF_UP))
        v.add(a.quantize(q, ROUND_DOWN))
    return v


def _matches(x: Decimal, unit: str, allowed: set[Decimal]) -> bool:
    if unit == "%":
        cands = [x, x / 100]
    elif unit in UNITS:
        cands = [x * UNITS[unit]]
    else:
        cands = [x]
    for c in cands:
        if c in allowed:
            return True
    places = max(0, -int(x.as_tuple().exponent))
    q = Decimal(1).scaleb(-places)
    for a in allowed:
        if unit == "%" and a.quantize(q, ROUND_HALF_UP) == x:
            return True
        if unit == "%" and abs(a) <= 1 and (a * 100).quantize(q, ROUND_HALF_UP) == x:
            return True
        if unit in UNITS:
            if (a / UNITS[unit]).quantize(q, ROUND_HALF_UP) == x:
                return True
            continue
        if x in _variants(a):
            return True
    return False


def ungrounded(text: str, allowed: set[Decimal]) -> list[str]:
    cleaned = _SKIP.sub(lambda m: " " * len(m.group(0)), text)
    bad: list[str] = []
    for m in _NUM.finditer(cleaned):
        raw = m.group("n")
        x = _dec(raw)
        if x is None:
            continue
        unit = (m.group("unit") or "").lower().rstrip("s")
        unit = {"×": "x", "crore": "crore", "lac": "lac"}.get(unit, unit)
        has_marker = bool(m.group("rs")) or unit in ("%", "x") or unit in UNITS
        if "." not in raw and "," not in raw and x <= 31 and not has_marker:
            continue
        if not _matches(x, "" if unit == "x" else unit, allowed):
            bad.append(m.group(0).strip())
    return bad


def redact(text: str, bad: Iterable[str]) -> str:
    """Replace ungrounded numbers with a visible marker (fallback after one retry)."""
    for b in sorted(set(bad), key=len, reverse=True):
        text = re.sub(rf"(?<![\w.]){re.escape(b)}(?![\w])", "[unverified]", text)
    return text

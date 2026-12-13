"""Helpers shared by the workflows."""

from __future__ import annotations

from decimal import Decimal

from retcom_market.specialists.contract import SpecialistResult


def fact(r: SpecialistResult | None, key: str) -> Decimal | None:
    """A numeric fact (or calculation value) of a specialist result, None if absent."""
    if r is None:
        return None
    for f in r.facts:
        if f.key == key and isinstance(f.value, Decimal):
            return f.value
    return None


def text_fact(r: SpecialistResult | None, key: str) -> str | None:
    if r is None:
        return None
    for f in r.facts:
        if f.key == key and isinstance(f.value, str):
            return f.value
    return None


def usable(r: SpecialistResult | None) -> bool:
    return r is not None and r.status in ("ok", "partial")

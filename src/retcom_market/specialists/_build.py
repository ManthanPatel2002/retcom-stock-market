"""Small helper that collects facts and calculations with one source, so adapters stay short."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from retcom_market.specialists.contract import Calculation, Fact, Value

Q = {"price": Decimal("0.01"), "pct": Decimal("0.01"), "ratio": Decimal("0.001")}


def q(x: Decimal | None, kind: str = "price") -> Decimal | None:
    return None if x is None else x.quantize(Q[kind])


class Builder:
    def __init__(self, source: str, as_of: datetime | None) -> None:
        self.source = source
        self.as_of = as_of
        self.facts: list[Fact] = []
        self.calcs: list[Calculation] = []

    def fact(self, key: str, label: str, value: Value, unit: str = "", source: str = "") -> None:
        self.facts.append(
            Fact(
                key=key,
                label=label,
                value=value,
                unit=unit,
                source=source or self.source,
                as_of=self.as_of,
            )
        )

    def calc(
        self,
        key: str,
        label: str,
        formula: str,
        value: Decimal | None,
        unit: str = "",
        inputs: dict[str, str] | None = None,
    ) -> None:
        """A computed number: recorded as a calculation and, when defined, as a fact."""
        self.calcs.append(
            Calculation(id=key, formula=formula, inputs=inputs or {}, value=value, unit=unit)
        )
        if value is not None:
            self.fact(key, label, value, unit)

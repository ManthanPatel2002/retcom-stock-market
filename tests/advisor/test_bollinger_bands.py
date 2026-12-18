"""Bollinger Bands (20, 2) with population sigma, per knowledge 05-technical-analysis."""

from __future__ import annotations

from decimal import Decimal

import pytest

from retcom_market.advisor.indicators import bollinger

D = Decimal


def test_matches_hand_computed_values() -> None:
    closes = [D(i) for i in range(1, 21)]  # mean 10.5, population variance (n^2 - 1) / 12
    mid, up, lo = bollinger(closes, 20)
    assert mid[-1] == D("10.5") and up[:-1] == [None] * 19
    sd = (D(399) / 12).sqrt()
    assert up[-1] == D("10.5") + 2 * sd and lo[-1] == D("10.5") - 2 * sd
    assert abs(up[-1] - D("22.03256259")) < D("1e-8")  # type: ignore[operator]


def test_flat_series_has_zero_width_and_bad_period_is_refused() -> None:
    mid, up, lo = bollinger([D(100)] * 25, 20)
    assert up[-1] == lo[-1] == mid[-1] == D(100)
    with pytest.raises(ValueError):
        bollinger([D(1)], 0)

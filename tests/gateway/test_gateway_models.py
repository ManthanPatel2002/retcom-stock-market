"""Normalized market-data models: strict shapes, aware times, labelled periods, missing ≠ 0."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from retcom_market.gateway.models import (
    Bar,
    BarSeries,
    FundamentalPeriod,
    InstrumentRef,
    NewsItem,
    Provenance,
    Quote,
    fingerprint,
    missing,
    status_for,
)

T = datetime(2026, 12, 18, 4, 0, tzinfo=UTC)
P = Provenance(provider="t", retrieved_at=T)
REF = InstrumentRef(exchange="NSE", symbol="INFY")


def test_naive_times_and_unknown_fields_are_refused() -> None:
    with pytest.raises(ValidationError):
        Quote(instrument=REF, ts=datetime(2026, 12, 18), ltp=Decimal(1), prov=P)
    with pytest.raises(ValidationError):
        Quote(instrument=REF, ts=T, ltp=Decimal(1), prov=P, token="x")  # type: ignore[call-arg]


def test_negative_price_and_bad_symbol_are_refused() -> None:
    with pytest.raises(ValidationError):
        Quote(instrument=REF, ts=T, ltp=Decimal(-1), prov=P)
    with pytest.raises(ValidationError):
        InstrumentRef(exchange="NSE", symbol="infy; drop table")


def test_ohlc_consistency_and_series_order() -> None:
    d = Decimal
    with pytest.raises(ValidationError):
        Bar(ts=T, interval="1d", open=d(10), high=d(9), low=d(8), close=d(9))
    b1 = Bar(ts=T, interval="1d", open=d(10), high=d(11), low=d(9), close=d(10))
    b0 = b1.model_copy(update={"ts": datetime(2026, 12, 17, 4, 0, tzinfo=UTC)})
    with pytest.raises(ValidationError):
        BarSeries(instrument=REF, interval="1d", bars=(b1, b0), prov=P)
    with pytest.raises(ValidationError):
        BarSeries(instrument=REF, interval="1d", bars=(b1, b1), prov=P)


def test_fundamental_periods_are_labelled_and_missing_is_none() -> None:
    f = FundamentalPeriod(
        symbol="INFY",
        period_end=date(2026, 3, 31),
        period_type="Y",
        metrics={"revenue": Decimal(100), "ebitda": None},
        prov=P,
    )
    assert f.metrics["ebitda"] is None
    with pytest.raises(ValidationError):
        FundamentalPeriod(symbol="INFY", period_end=date(2026, 3, 31), metrics={}, prov=P)  # type: ignore[call-arg]
    with pytest.raises(ValidationError):
        FundamentalPeriod(
            symbol="INFY", period_end=date(2026, 3, 31), period_type="Y",
            metrics={"made_up_metric": Decimal(1)}, prov=P,
        )  # fmt: skip


def test_news_urls_must_be_http_and_fingerprint_dedups() -> None:
    a = fingerprint("Infosys wins  $1bn deal", "Reuters", T)
    b = fingerprint("infosys wins $1bn deal", "reuters ", T)
    assert a == b
    with pytest.raises(ValidationError):
        NewsItem(
            kind="news", title="x", publisher="p", url="javascript:alert(1)",
            fingerprint=a, prov=P,
        )  # fmt: skip


def test_missing_and_status_helpers() -> None:
    m = missing(a=1, b=None, c=None)
    assert m == ("b", "c")
    assert status_for(m, ("b",)) == "invalid"
    assert status_for(m, ()) == "partial"
    assert status_for((), ()) == "valid"

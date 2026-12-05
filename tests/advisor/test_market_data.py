from datetime import UTC, datetime
from decimal import Decimal

import pandas as pd

from retcom_market.advisor.data import market as mk


def frame(rows):
    idx = pd.to_datetime([r[0] for r in rows])
    return pd.DataFrame(
        [r[1:] for r in rows], index=idx, columns=["Open", "High", "Low", "Close", "Volume"]
    )


def test_frame_to_bars_validates_and_counts_drops():
    f = frame(
        [
            ("2026-12-01", 100.0, 101.0, 99.0, 100.5, 1000),
            ("2026-12-02", float("nan"), 101.0, 99.0, 100.0, 10),  # NaN open
            ("2026-12-03", 100.0, 99.0, 98.0, 99.5, 10),  # high < open
            ("2026-12-04", 100.0, 102.0, 99.5, 101.234, float("nan")),
        ]
    )
    bars, dropped = mk.frame_to_bars(f)
    assert dropped == 2
    assert [b.close for b in bars] == [Decimal("100.50"), Decimal("101.23")]
    assert bars[0].ts.tzinfo is not None and bars[1].volume == 0


def test_yahoo_daily_batches_and_reports_failures():
    calls = []

    def dl(syms, **kw):
        calls.append((tuple(syms), kw["threads"], kw["interval"]))
        if "BAD.NS" in syms:
            raise RuntimeError("boom")
        f = frame([("2026-12-01", 10.0, 11.0, 9.0, 10.0, 5)])
        return pd.concat({s: f for s in syms}, axis=1)

    y = mk.YahooDaily(dl, batch=2)
    out = y.histories({"A": "A.NS", "B": "B.NS", "C": "BAD.NS"})
    assert len(calls) == 2 and calls[0] == (("A.NS", "B.NS"), False, "1d")
    assert out["A"].last is not None and out["A"].last.close == Decimal("10.00")
    assert out["C"].bars == [] and out["C"].errors == ["download_failed:RuntimeError"]


def test_universe_and_helpers():
    u = mk.load_universe()
    assert len(u) >= 40 and all(m.symbol.isupper() for m in u)
    bars, _ = mk.frame_to_bars(
        frame(
            [
                ("2026-12-01", 100.0, 101.0, 99.0, 100.0, 1),
                ("2026-12-02", 100.0, 111.0, 99.0, 110.0, 1),
            ]
        )
    )
    assert mk.change_pct(bars) == Decimal(10)
    assert mk.change_pct(bars[:1]) is None
    now = datetime(2026, 12, 2, 1, 0, tzinfo=UTC)
    assert mk.age_minutes(bars[-1], now) == Decimal(60)

"""Market regime classifier (knowledge/20-recommendation-playbooks/recommendation-framework.md#2).

Missing inputs give ``unknown`` for that dimension; allowed styles then use the most restrictive
answer across the possible states (never assume the friendly case).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from retcom_market.advisor import indicators as ind

Trend = Literal["up", "down", "range", "unknown"]
Vol = Literal["low", "normal", "high", "stress", "unknown"]
Breadth = Literal["healthy", "neutral", "weak", "washed_out", "unknown"]
Macro = Literal["easing", "tightening", "neutral", "unknown"]
Fit = Literal["full", "caution", "no"]
STYLES = (
    "long_breakout",
    "mean_reversion_long",
    "short",
    "option_buy",
    "option_sell_defined",
    "long_term_add",
)


@dataclass(frozen=True)
class Regime:
    trend: Trend
    trending: bool | None
    vol: Vol
    breadth: Breadth
    macro: Macro
    vix: Decimal | None
    vix_pct: Decimal | None
    breadth_pct: Decimal | None

    def as_dict(self) -> dict[str, str]:
        return {
            "trend": self.trend,
            "trending": str(self.trending),
            "vol": self.vol,
            "breadth": self.breadth,
            "macro": self.macro,
            "vix": str(self.vix) if self.vix is not None else "n/a",
            "vix_pct": str(self.vix_pct) if self.vix_pct is not None else "n/a",
            "breadth_pct": str(self.breadth_pct) if self.breadth_pct is not None else "n/a",
        }


def classify_trend(bars: Sequence[ind.Bar]) -> tuple[Trend, bool | None]:
    if len(bars) < 221:
        return "unknown", None
    closes = [b.close for b in bars]
    s50, s200 = ind.sma(closes, 50), ind.sma(closes, 200)
    a = ind.adx(bars, 14)[-1]
    c, m50, m200, m200_20 = closes[-1], s50[-1], s200[-1], s200[-21]
    if m50 is None or m200 is None or m200_20 is None:
        return "unknown", None
    slope = m200 - m200_20
    trending = None if a is None else a > 25
    if c > m200 and m50 > m200 and slope > 0:
        return "up", trending
    if c < m200 and m50 < m200 and slope < 0:
        return "down", trending
    return "range", trending


def classify_vol(vix_history: Sequence[Decimal]) -> tuple[Vol, Decimal | None, Decimal | None]:
    if len(vix_history) < 60:
        return "unknown", (vix_history[-1] if vix_history else None), None
    hist = list(vix_history[-252:])
    now = hist[-1]
    pct = Decimal(sum(1 for v in hist if v <= now)) / len(hist) * 100
    if now > 25:
        return "stress", now, pct
    if pct > 80:
        return "high", now, pct
    if pct < 30:
        return "low", now, pct
    return "normal", now, pct


def classify_breadth(pct_above_200: Decimal | None) -> Breadth:
    if pct_above_200 is None:
        return "unknown"
    if pct_above_200 < 15:
        return "washed_out"
    if pct_above_200 < 40:
        return "weak"
    if pct_above_200 <= 60:
        return "neutral"
    return "healthy"


def breadth_pct(universe: Sequence[Sequence[ind.Bar]]) -> Decimal | None:
    """% of stocks above their 200-DMA; None if fewer than 50 names have 200 bars."""
    counted = above = 0
    for bars in universe:
        if len(bars) < 200:
            continue
        s = ind.sma([b.close for b in bars], 200)[-1]
        if s is None:
            continue
        counted += 1
        above += bars[-1].close > s
    return Decimal(above) / counted * 100 if counted >= 50 else None


# Allowed-styles table (framework #2). Keys: (trend, vol bucket) with breadth refinement below.
_TABLE: dict[str, dict[str, Fit]] = {
    "up_calm": dict(zip(STYLES, ("full", "full", "no", "full", "full", "full"), strict=True)),
    "up_high": dict(
        zip(STYLES, ("caution", "caution", "no", "caution", "full", "full"), strict=True)
    ),
    "range": dict(zip(STYLES, ("caution", "full", "caution", "no", "full", "full"), strict=True)),
    "down_normal": dict(zip(STYLES, ("no", "no", "full", "full", "caution", "full"), strict=True)),
    "down_stress": dict(zip(STYLES, ("no", "no", "caution", "caution", "no", "full"), strict=True)),
}
_ORDER: dict[Fit, int] = {"no": 0, "caution": 1, "full": 2}


def _row(trend: Trend, vol: Vol) -> list[str]:
    if trend == "unknown":
        return list(_TABLE)
    if trend == "range":
        return ["range"]
    if trend == "up":
        return {
            "low": ["up_calm"],
            "normal": ["up_calm"],
            "high": ["up_high"],
            "stress": ["up_high"],
            "unknown": ["up_calm", "up_high"],
        }[vol]
    return {"stress": ["down_stress"], "unknown": ["down_normal", "down_stress"]}.get(
        vol, ["down_normal"]
    )


def allowed_styles(r: Regime) -> dict[str, Fit]:
    rows = _row(r.trend, r.vol)
    out: dict[str, Fit] = {}
    for s in STYLES:
        worst = min((_TABLE[k][s] for k in rows), key=lambda f: _ORDER[f])
        if (
            s == "long_breakout"
            and r.trend == "up"
            and r.breadth in ("weak", "washed_out", "unknown")
        ):
            worst = min(
                worst, "caution", key=lambda f: _ORDER[f]
            )  # full size needs healthy breadth
        out[s] = worst
    return out


def fit_value(f: Fit) -> Decimal:
    return {"full": Decimal(1), "caution": Decimal("0.5"), "no": Decimal(0)}[f]


def classify(
    index_bars: Sequence[ind.Bar],
    vix_history: Sequence[Decimal],
    pct_above_200: Decimal | None,
    macro: Macro = "unknown",
) -> Regime:
    trend, trending = classify_trend(index_bars)
    vol, vix, vix_pct = classify_vol(vix_history)
    return Regime(
        trend, trending, vol, classify_breadth(pct_above_200), macro, vix, vix_pct, pct_above_200
    )

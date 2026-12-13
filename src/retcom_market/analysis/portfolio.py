"""Paper portfolio review: weights, concentration (HHI), sector exposure, open risk ("heat"),
unrealized P&L and drawdown, checked against the caps in advisor/defaults/risk.toml.

HHI = sum(weight_i^2) over position weights in % of invested value (0-10,000);
effective number of positions = 10,000 / HHI. Positions without a stop add no known risk and are
listed as such (never assumed)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from retcom_market.advisor.risk import RiskConfig, load_risk_config

D = Decimal
ZERO = Decimal(0)


def _q(x: Decimal, p: str = "0.01") -> Decimal:
    return x.quantize(D(p), ROUND_HALF_UP)


@dataclass(frozen=True)
class PositionIn:
    symbol: str
    qty: int
    avg_price: Decimal
    last_price: Decimal | None  # None = no price: excluded from weights, listed
    sector: str | None = None
    stop: Decimal | None = None


@dataclass
class PortfolioReview:
    capital_inr: Decimal
    invested_inr: Decimal
    cash_inr: Decimal
    unrealized_pnl_inr: Decimal
    weights_pct: dict[str, Decimal]
    sector_pct: dict[str, Decimal]
    hhi: Decimal | None
    effective_positions: Decimal | None
    open_risk_inr: Decimal
    open_risk_pct: Decimal
    drawdown_pct: Decimal | None
    flags: list[str] = field(default_factory=list)
    unpriced: list[str] = field(default_factory=list)
    no_stop: list[str] = field(default_factory=list)


def review(
    positions: Sequence[PositionIn],
    capital_inr: Decimal,
    *,
    peak_equity_inr: Decimal | None = None,
    realized_pnl_inr: Decimal = ZERO,
    risk: RiskConfig | None = None,
) -> PortfolioReview:
    if capital_inr <= 0:
        raise ValueError("capital must be positive")
    risk = risk or load_risk_config()
    live = [p for p in positions if p.qty > 0]
    priced = [p for p in live if p.last_price is not None and p.last_price > 0]
    values = {p.symbol: p.qty * p.last_price for p in priced if p.last_price is not None}
    invested = sum(values.values(), D(0))
    cost = sum((p.qty * p.avg_price for p in priced), D(0))
    unreal = invested - cost
    weights = {s: _q(v / invested * 100) for s, v in values.items()} if invested > 0 else {}
    sectors: dict[str, Decimal] = {}
    for p in priced:
        key = p.sector or "unknown"
        sectors[key] = sectors.get(key, D(0)) + values[p.symbol]
    sector_pct = {k: _q(v / invested * 100) for k, v in sectors.items()} if invested > 0 else {}
    hhi = sum((w * w for w in weights.values()), D(0)) if weights else None
    eff = _q(D(10_000) / hhi, "0.1") if hhi else None
    open_risk = D(0)
    no_stop: list[str] = []
    sector_risk: dict[str, Decimal] = {}
    for p in priced:
        if p.stop is None:
            no_stop.append(p.symbol)
        elif p.last_price is not None and p.stop < p.last_price:
            r_inr = (p.last_price - p.stop) * p.qty
            open_risk += r_inr
            key = p.sector or "unknown"
            sector_risk[key] = sector_risk.get(key, D(0)) + r_inr
    equity = capital_inr + realized_pnl_inr + unreal
    dd = None
    if peak_equity_inr is not None and peak_equity_inr > 0:
        dd = _q(max(D(0), (peak_equity_inr - equity) / peak_equity_inr * 100))
    out = PortfolioReview(
        capital_inr=capital_inr,
        invested_inr=_q(invested),
        cash_inr=_q(capital_inr + realized_pnl_inr - cost),
        unrealized_pnl_inr=_q(unreal),
        weights_pct=weights,
        sector_pct=sector_pct,
        hhi=_q(hhi) if hhi is not None else None,
        effective_positions=eff,
        open_risk_inr=_q(open_risk),
        open_risk_pct=_q(open_risk / equity * 100) if equity > 0 else D(0),
        drawdown_pct=dd,
        unpriced=[p.symbol for p in live if p not in priced],
        no_stop=no_stop,
    )
    for s, v in values.items():
        pct = v / equity * 100 if equity > 0 else D(0)
        if pct > risk.max_position_pct:
            out.flags.append(f"{s} is {_q(pct)}% of equity (cap {risk.max_position_pct}%).")
    if out.open_risk_pct > risk.max_open_risk_pct:
        out.flags.append(f"Open risk {out.open_risk_pct}% is above {risk.max_open_risk_pct}%.")
    for sec, r_inr in sector_risk.items():
        pct = r_inr / equity * 100 if equity > 0 else D(0)
        if sec != "unknown" and pct > risk.sector_open_risk_pct:
            out.flags.append(
                f"Open risk in {sec} is {_q(pct)}% (cap {risk.sector_open_risk_pct}%)."
            )
    if dd is not None and dd >= risk.drawdown_half_size_pct:
        out.flags.append(
            f"Drawdown {dd}% reached the half-size level ({risk.drawdown_half_size_pct}%)."
        )
    return out

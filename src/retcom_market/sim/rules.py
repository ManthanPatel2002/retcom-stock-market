"""Dated paper-trading rules: charges, broker fees, sessions, holidays, margin and fill params.

Loaded from ``defaults/paper_rules.toml``. Point-in-time lookups: the row with the latest
``effective_from`` on or before the trade date wins
(knowledge/02-official-sources/rules-data-spec.md).
"""

from __future__ import annotations

import hashlib
import tomllib
from collections.abc import Iterable
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from functools import lru_cache
from importlib import resources
from pathlib import Path
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr

from retcom_market.sim.types import Exchange

IST = ZoneInfo("Asia/Kolkata")
Rate = Annotated[Decimal, Field(ge=0, le=Decimal("0.5"))]
Rupees = Annotated[Decimal, Field(ge=0, le=Decimal("10000"))]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ChargeRow(_Strict):
    key: str
    effective_from: date
    source: str
    stt_buy: Rate
    stt_sell: Rate
    stt_exercise: Rate = Decimal(0)
    stamp_buy: Rate
    exch: dict[str, Rate]
    ipft: Rate
    verify: bool = False


class Common(_Strict):
    effective_from: date
    sebi_per_crore: Rupees
    gst: Rate


class Broker(_Strict):
    key: str
    effective_from: date
    source: str
    equity_pct: Rate
    equity_cap: Rupees
    equity_min: Rupees
    derivative_flat: Rupees
    dp_per_sell_scrip: Rupees
    auto_sqoff_fee: Rupees


class SessionRow(_Strict):
    exchange: Exchange
    effective_from: date
    open: time
    close: time
    mis_squareoff: time
    mis_no_new_after: time
    close_winter: time | None = None
    mis_squareoff_winter: time | None = None
    source: str


class MarginClass(_Strict):
    span_pct: Rate
    exposure_pct: Rate


class MarginParams(_Strict):
    default_mis_leverage: Annotated[Decimal, Field(gt=0, le=50)]
    min_var_elm: Rate
    vol_scan: Rate
    short_option_min_pct: Rate
    expiry_week_delivery: tuple[Rate, ...]
    rms_squareoff_loss_pct: Annotated[Decimal, Field(gt=0, le=1)]
    classes: dict[str, MarginClass]


class FillParams(_Strict):
    latency_ms: Annotated[int, Field(ge=0, le=10_000)]
    slippage_bps: Annotated[Decimal, Field(ge=0, le=500)]
    stale_quote_seconds: Annotated[int, Field(gt=0, le=3600)]
    ltp_mode_half_spread_bps: dict[str, Annotated[Decimal, Field(ge=0, le=5000)]]
    fat_finger_pct: Annotated[Decimal, Field(gt=0, le=10)]
    fat_finger_option_pct: Annotated[Decimal, Field(gt=0, le=100)]


class Holidays(_Strict):
    EQ: tuple[date, ...] = ()
    EQ_VERIFIED_YEARS: tuple[int, ...] = ()
    MCX: tuple[date, ...] = ()
    MCX_EVENING_OPEN: tuple[date, ...] = ()


class Session(_Strict):
    """Resolved session for one exchange on one day, in UTC."""

    open: datetime
    close: datetime
    mis_squareoff: datetime
    mis_no_new_after: datetime


class RiskResponse(_Strict):
    """What the engine does when an account's daily loss limit is hit. New entries are always
    blocked for the rest of the session; that part is not configurable."""

    cancel_pending_entries_on_daily_loss: bool = True
    # Auto square-off on a daily-loss breach is refused until a liquidation policy is documented
    # and tested (M1 brief §5.5). Only ``false`` loads.
    square_off_on_daily_loss: Literal[False] = False


class SimRules(_Strict):
    charges: tuple[ChargeRow, ...]
    common: Common
    brokers: tuple[Broker, ...]
    sessions: tuple[SessionRow, ...]
    holidays: Holidays
    margin: MarginParams
    fills: FillParams
    risk: RiskResponse = RiskResponse()
    _version: str = PrivateAttr(default="unversioned")

    @property
    def version(self) -> str:
        """Content hash of the rules file these rules were loaded from (``sha256:<12 hex>``).

        Recorded with every backtest and paper result, so a result can be traced to the exact
        charges, sessions and fill parameters that produced it."""
        return self._version

    def charge_row(self, key: str, day: date) -> ChargeRow:
        return _latest([r for r in self.charges if r.key == key], f"charges[{key}]", day)

    def broker(self, key: str, day: date) -> Broker:
        return _latest([b for b in self.brokers if b.key == key], f"broker[{key}]", day)

    def session_row(self, exchange: Exchange, day: date) -> SessionRow:
        return _latest(
            [s for s in self.sessions if s.exchange is exchange], f"session[{exchange}]", day
        )

    def is_trading_day(self, exchange: Exchange, day: date) -> bool:
        if day.weekday() >= 5:
            return False
        hol = self.holidays.MCX if exchange is Exchange.MCX else self.holidays.EQ
        return day not in hol

    def session(self, exchange: Exchange, day: date) -> Session | None:
        """Session times for ``day`` (None on a holiday/weekend). MCX close follows US DST."""
        if not self.is_trading_day(exchange, day):
            return None
        row = self.session_row(exchange, day)
        close, sq = row.close, row.mis_squareoff
        if exchange is Exchange.MCX and not us_dst(day):
            close = row.close_winter or close
            sq = row.mis_squareoff_winter or sq
        if exchange is Exchange.MCX and day in self.holidays.MCX_EVENING_OPEN:
            # Morning closed, evening open (exchange-announced): open at 17:00 IST.
            row_open = time(17, 0)
        else:
            row_open = row.open
        return Session(
            open=_utc(day, row_open),
            close=_utc(day, close),
            mis_squareoff=_utc(day, sq),
            mis_no_new_after=_utc(day, row.mis_no_new_after),
        )

    def next_trading_day(self, exchange: Exchange, day: date) -> date:
        d = day + timedelta(days=1)
        for _ in range(30):
            if self.is_trading_day(exchange, d):
                return d
            d += timedelta(days=1)
        raise ValueError("no trading day within 30 days")

    def margin_class(self, name: str) -> MarginClass:
        try:
            return self.margin.classes[name]
        except KeyError as e:
            raise KeyError(f"unknown margin class {name!r}") from e


def us_dst(day: date) -> bool:
    """US daylight saving: second Sunday of March to first Sunday of November."""
    march = date(day.year, 3, 1)
    start = march + timedelta(days=(6 - march.weekday()) % 7 + 7)
    nov = date(day.year, 11, 1)
    end = nov + timedelta(days=(6 - nov.weekday()) % 7)
    return start <= day < end


def _utc(day: date, t: time) -> datetime:
    return datetime.combine(day, t, tzinfo=IST).astimezone(ZoneInfo("UTC"))


def _latest[T: ChargeRow | Broker | SessionRow](rows: list[T], what: str, day: date) -> T:
    best = [r for r in rows if r.effective_from <= day]
    if not best:
        raise LookupError(f"no {what} effective on {day}")
    return max(best, key=lambda r: r.effective_from)


@lru_cache(maxsize=4)
def load_rules(path: str | None = None) -> SimRules:
    if path is None:
        raw = (
            resources.files("retcom_market.sim").joinpath("defaults/paper_rules.toml").read_bytes()
        )
    else:
        raw = Path(path).read_bytes()
    rules = SimRules.model_validate(tomllib.loads(raw.decode("utf-8")))
    rules._version = "sha256:" + hashlib.sha256(raw).hexdigest()[:12]
    return rules


# The exchange transaction charge rows apply from 2020-07-01 at the total documented from
# 2024-10-01 (secondary sources; the NSE circulars, FA73061 included, were not read). Before that
# date NSE used turnover slabs that are not encoded (docs/HISTORICAL_COSTS.md, F-17).
EXCHANGE_CHARGE_RATE_FROM = date(2024, 10, 1)


def cost_basis(days: Iterable[date]) -> dict[str, object]:
    """Disclosure stored with every backtest report: how many trades were costed with today's
    exchange-charge rate for a period before that rate was documented."""
    early = sum(1 for d in days if d < EXCHANGE_CHARGE_RATE_FROM)
    return {
        "exchange_charge_rate_from": EXCHANGE_CHARGE_RATE_FROM.isoformat(),
        "trades_before_rate_date": early,
        "approximate": early > 0,
        "status": "documented assumption, not verified against the primary NSE circulars",
        "evidence_needed": "NSE transaction-charge circulars 2020-2024 and NSE/FA/73061",
    }


def provenance(rules: SimRules | None = None) -> dict[str, str]:
    """Which simulator code and which rules file produced a result (stored with every report)."""
    from retcom_market.sim import SIM_VERSION

    return {"sim_version": SIM_VERSION, "rules_version": (rules or load_rules()).version}

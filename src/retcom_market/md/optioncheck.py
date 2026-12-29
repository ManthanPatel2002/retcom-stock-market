"""Clean and check downloaded option history before any backtest may read it.

One raw file per expiry -> one clean file: UTC time, exact copies removed, impossible or conflicting
rows dropped (and counted). The file is then compared with *our own* index minutes: near the money,
call - put + strike must equal the index apart from a small carry (put-call parity, knowledge
14-derivatives). A wrong clock, a wrong day or invented prices would fail this.

``CHECK.json`` keeps every verdict; ``OptionStore`` reads only files that passed.
"""

from __future__ import annotations

import json
import logging
import os
from collections.abc import Mapping
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any

# The dataset stores "+05:30" as its time zone, which Polars refuses to parse by default.
os.environ.setdefault("POLARS_IGNORE_TIMEZONE_PARSE_ERROR", "1")

import polars as pl

from retcom_market.md import bulk, optionhist

log = logging.getLogger("retcom.md.optioncheck")
IST = "Asia/Kolkata"
OPEN, CLOSE = time(9, 15), time(15, 30)
STEP = {"NIFTY": 50, "BANKNIFTY": 100}
KEY = ["ts", "strike", "kind"]
MAX_BASIS_BP = 60.0  # median |call - put + strike - index|, in 1/100 of a percent of the index
MIN_PARITY = 200  # minutes to compare, or the file cannot be judged
MAX_EVENING = 0.05  # share outside normal hours: the one-hour Diwali session is about 2%
VERSION = 2  # raise it when the rules change: refused files are then judged again
MAX_BAD = 0.01  # share of impossible or conflicting rows
RAW = {"timestamp", "open", "high", "low", "close", "volume", "open_interest", "symbol",
       "strike", "option_type", "expiry"}  # fmt: skip
_COLUMNS: dict[str, pl.DataType] = {
    "ts": pl.Datetime("us", "UTC"), "strike": pl.Int32(), "kind": pl.String(),
    "open": pl.Float64(), "high": pl.Float64(), "low": pl.Float64(), "close": pl.Float64(),
    "volume": pl.Int64(), "oi": pl.Int64(),
}  # fmt: skip
SCHEMA = pl.Schema(_COLUMNS)


def clean_dir(data_dir: Path) -> Path:
    return data_dir / "options" / "clean"


def normalize(
    raw: pl.DataFrame, underlying: str, expiry: date
) -> tuple[pl.DataFrame, dict[str, Any]]:
    """Clean rows and what was removed. Raises ValueError when the file is not what it claims."""
    if missing := RAW - set(raw.columns):
        raise ValueError(f"columns missing: {sorted(missing)}")
    if raw["symbol"].unique().to_list() != [underlying]:
        raise ValueError("another underlying inside")
    if raw["expiry"].cast(pl.String).unique().to_list() != [expiry.isoformat()]:
        raise ValueError("another expiry inside")
    d = raw.select(
        pl.col("timestamp").dt.convert_time_zone("UTC").dt.cast_time_unit("us").alias("ts"),
        pl.col("strike").cast(pl.Int32),
        pl.col("option_type").cast(pl.String).alias("kind"),
        *(pl.col(c).cast(pl.Float64) for c in ("open", "high", "low", "close")),
        pl.col("volume").cast(pl.Int64).fill_null(0),
        pl.col("open_interest").cast(pl.Int64).fill_null(0).alias("oi"),
    )
    n = d.height
    d = d.unique()
    copies = n - d.height
    local = pl.col("ts").dt.convert_time_zone(IST)
    ok = (
        pl.all_horizontal(
            pl.col(c).is_finite() & (pl.col(c) > 0) for c in ("open", "high", "low", "close")
        )
        & (pl.col("high") >= pl.max_horizontal("open", "close", "low"))
        & (pl.col("low") <= pl.min_horizontal("open", "close"))
        & pl.col("kind").is_in(["CE", "PE"])
        & (pl.col("strike") > 0)
        & (pl.col("volume") >= 0)
        & (pl.col("oi") >= 0)
        & (local.dt.date() <= expiry)
    )
    d = d.with_columns(ok.fill_null(False).alias("ok"))
    bad = int((~d["ok"]).sum())
    d = d.filter("ok").drop("ok")
    valid = d.height
    d = d.filter(local.dt.time().is_between(OPEN, CLOSE))
    evening = valid - d.height
    conflict = d.select(pl.struct(KEY).is_duplicated().sum()).item()
    if conflict:  # two different prices for one minute: neither can be trusted
        d = d.filter(~pl.struct(KEY).is_duplicated())
    d = d.sort("kind", "strike", "ts").cast(SCHEMA)
    info = {
        "rows": d.height,
        "copies": copies,
        "bad": bad,
        "evening": evening,
        "conflicting": int(conflict),
    }
    return d, info


def parity(d: pl.DataFrame, spot: pl.DataFrame, step: int) -> dict[str, Any]:
    """How far option prices are from our own index minutes (columns ts, spot)."""
    near = d.join(spot, on="ts").filter((pl.col("strike") - pl.col("spot")).abs() <= step)
    x = near.pivot(on="kind", index=["ts", "strike", "spot"], values="close")
    if not {"CE", "PE"} <= set(x.columns):
        return {"minutes": 0, "median_bp": None, "p99_bp": None}
    x = x.drop_nulls(["CE", "PE"]).with_columns(
        ((pl.col("CE") - pl.col("PE") + pl.col("strike") - pl.col("spot")) / pl.col("spot") * 1e4)
        .abs()
        .alias("bp")
    )
    if x.is_empty():
        return {"minutes": 0, "median_bp": None, "p99_bp": None}
    q = [x["bp"].quantile(p) for p in (0.5, 0.99)]
    return {
        "minutes": x["ts"].n_unique(),
        "median_bp": round(float(q[0] or 0), 2),
        "p99_bp": round(float(q[1] or 0), 2),
    }


def verdict(info: Mapping[str, Any]) -> list[str]:
    why = []
    total = info["rows"] + info["bad"] + info["conflicting"] + info["evening"]
    if not info["rows"]:
        return ["no usable rows"]
    if (info["bad"] + info["conflicting"]) / total > MAX_BAD:
        why.append("too many impossible or conflicting rows")
    if info["evening"] / total > MAX_EVENING:
        why.append("too many prices outside market hours")
    p = info["parity"]
    if p["minutes"] < MIN_PARITY:
        why.append("too few minutes to compare with the index")
    elif p["median_bp"] > MAX_BASIS_BP:
        why.append("prices do not fit the index")
    if info["last_day"] != info["expiry"]:
        why.append("the expiry day is missing")
    return why


def index_minutes(root: Path, underlying: str, start: date, end: date) -> pl.DataFrame:
    j = next(j for j in bulk.universe_indices() if j.name == underlying)
    d = bulk.load(root, j.exchange, "ONE_MINUTE", j.token, start, end)
    return d.select(
        pl.col("ts").dt.cast_time_unit("us"), pl.col("close").cast(pl.Float64).alias("spot")
    )


def check(data_dir: Path) -> dict[str, Any]:
    """Clean every new raw file. Files already judged with the same checksum are left alone."""
    raw_root, out_root = optionhist.folder(data_dir), clean_dir(data_dir)
    src = json.loads((raw_root / "SOURCE.json").read_text())
    ledger = out_root / "CHECK.json"
    done: dict[str, Any] = json.loads(ledger.read_text()) if ledger.exists() else {}
    out_root.mkdir(parents=True, exist_ok=True)
    for u in optionhist.UNDERLYINGS:
        for exp in optionhist.expiries(raw_root, u):
            path = f"options/{u}/{exp.isoformat()}.parquet"
            sha = src["files"].get(path, {}).get("sha256")
            dst = optionhist.file_for(out_root, u, exp)
            old = done.get(path)
            if sha is None or (
                old and old["sha256"] == sha and (dst.exists() or old.get("rules") == VERSION)
            ):
                continue
            info: dict[str, Any] = {"sha256": sha, "rules": VERSION, "expiry": exp.isoformat()}
            try:
                d, got = normalize(pl.read_parquet(optionhist.file_for(raw_root, u, exp)), u, exp)
                days = d["ts"].dt.convert_time_zone(IST).dt.date()
                first, last = days.min(), days.max()
                info.update(got, days=days.n_unique(), first_day=str(first), last_day=str(last))
                if isinstance(first, date) and isinstance(last, date):
                    spot = index_minutes(data_dir / "hist", u, first, last)
                    info["parity"] = parity(d, spot, STEP[u])
                info["why"] = verdict(info)
            except (ValueError, KeyError, pl.exceptions.PolarsError) as e:
                info["why"] = [f"unreadable: {type(e).__name__}: {str(e)[:120]}"]
            if not info["why"]:
                dst.parent.mkdir(parents=True, exist_ok=True)
                tmp = dst.with_suffix(".part")
                d.write_parquet(tmp, compression="zstd")
                tmp.replace(dst)
            done[path] = info
            ledger.write_text(json.dumps(done, indent=1))
    return summary(done)


def summary(done: Mapping[str, Any]) -> dict[str, Any]:
    good = [x for x in done.values() if not x["why"]]
    med = sorted(x["parity"]["median_bp"] for x in good)
    return {
        "files": len(done),
        "passed": len(good),
        "refused": {k: x["why"] for k, x in done.items() if x["why"]},
        "rows": sum(x["rows"] for x in good),
        "copies_removed": sum(x["copies"] for x in good),
        "median_gap_to_index_bp": med[len(med) // 2] if med else None,
        "worst_file_gap_bp": med[-1] if med else None,
    }


class OptionStore:
    """Clean 1-minute option prices, one expiry in memory at a time."""

    def __init__(self, data_dir: Path) -> None:
        self.root = clean_dir(data_dir)
        self._have = {u: optionhist.expiries(self.root, u) for u in optionhist.UNDERLYINGS}
        self._at: tuple[str, date] | None = None
        self._df = pl.DataFrame(schema=SCHEMA)
        self.used: set[str] = set()

    def expiries(self, underlying: str) -> list[date]:
        return self._have.get(underlying, [])

    def leg(
        self, underlying: str, expiry: date, strike: int, kind: str, a: datetime, b: datetime
    ) -> dict[datetime, tuple[float, int]]:
        """Minute -> (close, volume) of one contract between ``a`` and ``b`` inclusive."""
        if self._at != (underlying, expiry):
            p = optionhist.file_for(self.root, underlying, expiry)
            self._df, self._at = pl.read_parquet(p), (underlying, expiry)
            self.used.add(f"{underlying}/{expiry.isoformat()}")
        d = self._df.filter(
            (pl.col("kind") == kind) & (pl.col("strike") == strike) & pl.col("ts").is_between(a, b)
        )
        return {t: (c, v) for t, c, v in d.select("ts", "close", "volume").iter_rows()}


def first_day(store: OptionStore, underlying: str) -> date | None:
    """The first file starts mid-way, so tests begin a week later."""
    e = store.expiries(underlying)
    return e[0] + timedelta(days=1) if e else None

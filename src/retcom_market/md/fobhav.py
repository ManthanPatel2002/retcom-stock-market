"""NSE's official daily F&O file (bhavcopy), downloaded BY HAND in a browser.

NSE's terms forbid automated collection, so nothing here touches the network: put the zip files
from https://www.nseindia.com/all-reports-derivatives into a folder and run
``python -m retcom_market.md options import-nse <folder>``. Both layouts are read (the old
``fo02JAN2023bhav.csv.zip`` and the one used since July 2024). The files are official, so they are
the judge for our unofficial 1-minute history: the day's high and low must agree.
"""

from __future__ import annotations

import io
import json
import zipfile
from collections.abc import Sequence
from datetime import date, datetime
from pathlib import Path
from typing import Any

import polars as pl

from retcom_market.md import optioncheck, optionhist

MAX_ZIP = 20 * 1024 * 1024
MAX_CSV = 200 * 1024 * 1024
TOLERANCE = 0.02  # high/low may differ by 2% (or 0.10 rupee): minute files miss odd-lot trades
MIN_VOLUME = 1000  # compare contracts that really traded
OLD = {
    "SYMBOL": "underlying", "EXPIRY_DT": "expiry", "STRIKE_PR": "strike", "OPTION_TYP": "kind",
    "OPEN": "open", "HIGH": "high", "LOW": "low", "CLOSE": "close", "SETTLE_PR": "settle",
    "CONTRACTS": "volume", "OPEN_INT": "oi", "TIMESTAMP": "day",
}  # fmt: skip
NEW = {
    "TckrSymb": "underlying", "XpryDt": "expiry", "StrkPric": "strike", "OptnTp": "kind",
    "OpnPric": "open", "HghPric": "high", "LwPric": "low", "ClsPric": "close",
    "SttlmPric": "settle", "TtlTradgVol": "volume", "OpnIntrst": "oi", "TradDt": "day",
}  # fmt: skip


class BadFile(ValueError):
    pass


def _day(s: str) -> date:
    for f in ("%Y-%m-%d", "%d-%b-%Y"):
        try:
            return datetime.strptime(s.strip().title(), f).date()
        except ValueError:
            continue
    raise BadFile("unknown date format")


def read(path: Path) -> tuple[date, pl.DataFrame]:
    """NIFTY and BANKNIFTY options of one day. Nothing is unpacked to disk."""
    if path.stat().st_size > MAX_ZIP:
        raise BadFile("zip too large")
    try:
        with zipfile.ZipFile(path) as z:
            names = [i for i in z.infolist() if i.filename.lower().endswith(".csv")]
            if len(names) != 1 or names[0].file_size > MAX_CSV:
                raise BadFile("expected one csv of normal size")
            with z.open(names[0]) as f:
                body = f.read(MAX_CSV + 1)
    except zipfile.BadZipFile as e:
        raise BadFile("not a zip file") from e
    if len(body) > MAX_CSV:
        raise BadFile("csv too large")
    try:
        raw = pl.read_csv(io.BytesIO(body), infer_schema=False, truncate_ragged_lines=True)
    except pl.exceptions.PolarsError as e:
        raise BadFile("unreadable csv") from e
    raw = raw.rename({c: c.strip() for c in raw.columns})
    names_map = next((m for m in (OLD, NEW) if set(m) <= set(raw.columns)), None)
    if names_map is None:
        raise BadFile("not an NSE F&O daily file")
    d = raw.select(pl.col(k).str.strip_chars().alias(v) for k, v in names_map.items()).filter(
        pl.col("underlying").is_in(optionhist.UNDERLYINGS) & pl.col("kind").is_in(["CE", "PE"])
    )
    if d.is_empty():
        raise BadFile("no index options inside")
    days = {_day(x) for x in d["day"].unique()}
    if len(days) != 1:
        raise BadFile("more than one day inside")
    exp = {x: _day(x) for x in d["expiry"].unique()}
    try:
        d = d.select(
            "underlying",
            pl.col("expiry").replace_strict(exp, return_dtype=pl.Date),
            pl.col("strike").cast(pl.Float64).cast(pl.Int32),
            "kind",
            *(pl.col(c).cast(pl.Float64) for c in ("open", "high", "low", "close", "settle")),
            *(pl.col(c).cast(pl.Float64).cast(pl.Int64) for c in ("volume", "oi")),
        )
    except pl.exceptions.PolarsError as e:
        raise BadFile("a price or quantity is not a number") from e
    if d.select(pl.any_horizontal(pl.col("high") < pl.col("low"), pl.col("low") < 0).any()).item():
        raise BadFile("impossible prices")
    return days.pop(), d


def compare(day: date, nse: pl.DataFrame, clean_root: Path) -> dict[str, int]:
    """Contracts of ``day`` whose high and low in our minute history agree with NSE."""
    same = total = 0
    for (u, exp), g in nse.filter(pl.col("volume") >= MIN_VOLUME).group_by("underlying", "expiry"):
        p = optionhist.file_for(clean_root, str(u), exp)
        if not p.exists():
            continue
        ours = (
            pl.read_parquet(p)
            .filter(pl.col("ts").dt.convert_time_zone(optioncheck.IST).dt.date() == day)
            .group_by("strike", "kind")
            .agg(pl.col("high").max().alias("h"), pl.col("low").min().alias("l"))
        )
        x = g.join(ours, on=["strike", "kind"]).select(
            pl.all_horizontal(
                (pl.col(a) - pl.col(b)).abs() <= pl.max_horizontal(pl.col(a) * TOLERANCE, 0.10)
                for a, b in (("high", "h"), ("low", "l"))
            ).alias("ok")
        )
        total += x.height
        same += int(x["ok"].sum())
    return {"contracts": total, "agree": same}


def import_folder(data_dir: Path, files: Sequence[Path]) -> dict[str, Any]:
    root = data_dir / "options" / "nse"
    root.mkdir(parents=True, exist_ok=True)
    out: dict[str, Any] = {"imported": [], "refused": {}, "contracts": 0, "agree": 0}
    for p in sorted(files):
        try:
            day, d = read(p)
        except BadFile as e:
            out["refused"][p.name] = str(e)
            continue
        tmp = root / f"{day.isoformat()}.part"
        d.write_parquet(tmp, compression="zstd")
        tmp.replace(root / f"{day.isoformat()}.parquet")
        c = compare(day, d, optioncheck.clean_dir(data_dir))
        out["imported"].append(day.isoformat())
        out["contracts"] += c["contracts"]
        out["agree"] += c["agree"]
    if out["imported"]:
        (root / "COMPARE.json").write_text(json.dumps(out, indent=1))
    return out

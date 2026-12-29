"""Option history from outside: download guard, cleaning, parity check, NSE files by hand."""

from __future__ import annotations

import hashlib
import json
import zipfile
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import polars as pl
import pytest

from retcom_market.md import fobhav, optioncheck, optionhist

EXP = date(2024, 3, 7)
T0 = datetime(2024, 3, 7, 4, 0, tzinfo=UTC)  # 09:30 IST
SPOT = 22_400.0


def raw(minutes: int = 300, shift: float = 0.0) -> pl.DataFrame:
    rows = []
    for m in range(minutes):
        for k in (22_350, 22_400, 22_450):
            for kind in ("CE", "PE"):
                px = 50.0 + (max(SPOT - k, 0) if kind == "CE" else max(k - SPOT, 0))
                px += shift if kind == "CE" else 0
                rows.append((T0 + timedelta(minutes=m), px, px + 1, px - 1, px, 100, 5000,
                             "2024-03-07", "NIFTY", k, kind, "2024-03-07"))  # fmt: skip
    cols = ["timestamp", "open", "high", "low", "close", "volume", "open_interest", "trading_day",
            "symbol", "strike", "option_type", "expiry"]  # fmt: skip
    return pl.DataFrame(rows, schema=cols, orient="row").with_columns(
        pl.col("timestamp").dt.convert_time_zone("Asia/Kolkata")
    )


# ── download ──────────────────────────────────────────────────────────────────────────────────
class Hub:
    def __init__(self, body: bytes, to: str = "https://cas-bridge.xethub.hf.co/x") -> None:
        self.body, self.to, self.fail = body, to, 0
        self.sha = hashlib.sha256(body).hexdigest()
        self.hosts: list[str] = []

    def __call__(self, r: httpx.Request) -> httpx.Response:
        self.hosts.append(r.url.host)
        if "/api/" in r.url.path:
            u = r.url.path.rsplit("/", 1)[1]
            good = {"type": "file", "path": f"options/{u}/2024-03-07.parquet",
                    "lfs": {"oid": self.sha, "size": len(self.body)}}  # fmt: skip
            odd = {**good, "path": f"options/{u}/../../x.parquet"}
            return httpx.Response(200, json=[good, odd, {"type": "directory", "path": "a"}])
        if r.url.host == "huggingface.co":
            assert optionhist.REVISION in r.url.path  # pinned, never "main"
            return httpx.Response(302, headers={"location": self.to})
        if self.fail:
            self.fail -= 1
            return httpx.Response(503)
        return httpx.Response(200, content=self.body)


def test_fetch_checks_the_checksum_and_can_be_repeated(tmp_path: Path) -> None:
    hub = Hub(b"data" * 100)
    hub.fail = 1
    go = lambda: optionhist.fetch(tmp_path, ["NIFTY"], httpx.MockTransport(hub), lambda _s: None)  # noqa: E731
    assert go() == {"new": 1, "kept": 0, "failed": []}
    assert go() == {"new": 0, "kept": 1, "failed": []}
    src = json.loads((tmp_path / "options/hf/SOURCE.json").read_text())
    assert "non-commercial" in src["licence"] and len(src["files"]) == 1
    hub.sha = "0" * 64  # the published checksum no longer matches
    out = go()
    assert out["new"] == 0 and "checksum" in out["failed"][0]
    assert not list(tmp_path.rglob("*.part"))


def test_a_redirect_to_another_host_is_refused(tmp_path: Path) -> None:
    for bad in ("https://evil.example/x", "http://cdn.hf.co/x", "https://evilhf.co/x"):
        out = optionhist.fetch(tmp_path, ["NIFTY"], httpx.MockTransport(Hub(b"x", bad)))
        assert "refused redirect" in out["failed"][0]


# ── cleaning ──────────────────────────────────────────────────────────────────────────────────
def test_copies_conflicts_and_impossible_rows_are_removed_and_counted() -> None:
    d = raw(5)
    twin = d.head(1).with_columns(pl.col("close") + 0.5)  # same minute, another price
    broken = d.tail(1).with_columns(pl.lit(-1.0).alias("low"))
    late = d.head(1).with_columns(pl.col("timestamp") + timedelta(hours=9))
    got, info = optioncheck.normalize(pl.concat([d, d, twin, broken, late]), "NIFTY", EXP)
    assert info == {"rows": 29, "copies": 30, "bad": 1, "evening": 1, "conflicting": 2}
    assert got["ts"][0].tzinfo is not None and got.schema == optioncheck.SCHEMA
    with pytest.raises(ValueError, match="another expiry"):
        optioncheck.normalize(d, "NIFTY", date(2024, 3, 14))
    with pytest.raises(ValueError, match="columns missing"):
        optioncheck.normalize(d.drop("close"), "NIFTY", EXP)


def test_only_files_that_fit_our_index_reach_the_store(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    spot = pl.DataFrame({"ts": [T0 + timedelta(minutes=m) for m in range(300)]}).with_columns(
        pl.col("ts").dt.cast_time_unit("us"), pl.lit(SPOT).alias("spot")
    )
    monkeypatch.setattr(optioncheck, "index_minutes", lambda *a: spot)
    root = optionhist.folder(tmp_path)
    files = {}
    for u, shift in (("NIFTY", 0.0), ("BANKNIFTY", 400.0)):  # 400 points off: another market
        p = optionhist.file_for(root, u, EXP)
        p.parent.mkdir(parents=True)
        raw(shift=shift).with_columns(pl.lit(u).alias("symbol")).write_parquet(p)
        files[f"options/{u}/{EXP}.parquet"] = {"sha256": "a"}
    (root / "SOURCE.json").write_text(json.dumps({"files": files}))
    out = optioncheck.check(tmp_path)
    assert (out["files"], out["passed"], out["median_gap_to_index_bp"]) == (2, 1, 0.0)
    assert out["refused"] == {f"options/BANKNIFTY/{EXP}.parquet": ["prices do not fit the index"]}
    store = optioncheck.OptionStore(tmp_path)
    assert store.expiries("NIFTY") == [EXP] and store.expiries("BANKNIFTY") == []
    leg = store.leg("NIFTY", EXP, 22_350, "CE", T0, T0 + timedelta(minutes=1))
    assert leg == {T0: (100.0, 100), T0 + timedelta(minutes=1): (100.0, 100)}
    assert optioncheck.first_day(store, "NIFTY") == EXP + timedelta(days=1)
    assert optioncheck.first_day(store, "BANKNIFTY") is None


# ── NSE files downloaded by hand ──────────────────────────────────────────────────────────────
OLD = ("INSTRUMENT,SYMBOL,EXPIRY_DT,STRIKE_PR,OPTION_TYP,OPEN,HIGH,LOW,CLOSE,SETTLE_PR,CONTRACTS,"
       "VAL_INLAKH,OPEN_INT,CHG_IN_OI,TIMESTAMP,\n"
       "FUTIDX,NIFTY,28-Mar-2024,0,XX,1,2,1,2,2,5,1,1,1,07-MAR-2024,\n"
       "OPTIDX,NIFTY,07-Mar-2024,22350,CE,100,101,99,100,100,2000,1,50,1,07-MAR-2024,\n"
       "OPTIDX,NIFTY,07-Mar-2024,22400,PE,50,90,49,50,50,2000,1,50,1,07-MAR-2024,\n")  # fmt: skip
NEW = ("TradDt,TckrSymb,XpryDt,StrkPric,OptnTp,OpnPric,HghPric,LwPric,ClsPric,SttlmPric,"
       "TtlTradgVol,OpnIntrst\n"
       "2024-07-08,BANKNIFTY,2024-07-10,52000.00,PE,1,2,1,2,2,10,20\n")  # fmt: skip


def zipped(p: Path, text: str, *more: str) -> Path:
    with zipfile.ZipFile(p, "w") as z:
        for i, t in enumerate((text, *more)):
            z.writestr(f"f{i}.csv", t)
    return p


def test_nse_files_of_both_layouts_judge_our_history(tmp_path: Path) -> None:
    clean, _ = optioncheck.normalize(raw(), "NIFTY", EXP)
    dst = optionhist.file_for(optioncheck.clean_dir(tmp_path), "NIFTY", EXP)
    dst.parent.mkdir(parents=True)
    clean.write_parquet(dst)
    inbox = tmp_path / "in"
    inbox.mkdir()
    files = [
        zipped(inbox / "a.zip", OLD),
        zipped(inbox / "b.zip", NEW),
        zipped(inbox / "c.zip", "x,y\n1,2\n"),
        zipped(inbox / "d.zip", NEW, NEW),
        zipped(inbox / "e.zip", NEW.replace(",1,2,1,2,", ",1,abc,1,2,")),
    ]
    (inbox / "f.zip").write_text("no zip")
    out: dict[str, Any] = fobhav.import_folder(tmp_path, [*files, inbox / "f.zip"])
    assert out["imported"] == ["2024-03-07", "2024-07-08"]
    assert (out["contracts"], out["agree"]) == (2, 1)  # the put's high differs
    assert set(out["refused"]) == {"c.zip", "d.zip", "e.zip", "f.zip"}
    assert pl.read_parquet(tmp_path / "options/nse/2024-07-08.parquet")["strike"].to_list() == [
        52000
    ]

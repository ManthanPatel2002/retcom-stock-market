"""Historical option prices from outside our own recorder, kept apart from it.

``fetch``: 1-minute bars of expired NIFTY / BANKNIFTY contracts from the Hugging Face dataset
``thetrademarkk/india-index-options-1m`` (CC BY-NC 4.0: personal, non-commercial use, never
redistributed). It is unofficial, so every file is pinned to one dataset revision, checked against
its published SHA-256 and quality-checked before a backtest may read it (``md/optioncheck.py``).

NSE's own daily files are not fetched here: NSE's terms forbid automated collection
(knowledge/news/sources-india.md#3a). ``md/fobhav.py`` reads the ones downloaded by hand.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import time
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from functools import partial
from pathlib import Path
from typing import Annotated, Any, Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

log = logging.getLogger("retcom.md.optionhist")
DATASET = "thetrademarkk/india-index-options-1m"
REVISION = "0f4800e43e6f96cec0794369d78eb4d3c4211ef5"  # 2026-07-12; a new one is a new decision
LICENCE = "CC BY-NC 4.0 (personal, non-commercial use only)"
HUB = "https://huggingface.co"
HOSTS = ("huggingface.co", ".huggingface.co", ".hf.co")  # downloads redirect to the Hub's own CDN
UNDERLYINGS = ("NIFTY", "BANKNIFTY")
MAX_FILE = 60 * 1024 * 1024
WORKERS = 3
TRIES = 4
_NAME = re.compile(r"^options/(NIFTY|BANKNIFTY)/(\d{4}-\d{2}-\d{2})\.parquet$")


class HistError(Exception):
    """The remote answered something we do not accept."""


class _Lfs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    oid: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    size: Annotated[int, Field(gt=0, le=MAX_FILE)]


class _Entry(BaseModel):
    model_config = ConfigDict(extra="ignore")
    type: Literal["file", "directory"]
    path: str
    lfs: _Lfs | None = None


class Remote(BaseModel):
    model_config = ConfigDict(frozen=True)
    underlying: str
    expiry: date
    path: str
    sha256: str
    size: int


def folder(data_dir: Path) -> Path:
    return data_dir / "options" / "hf"


def file_for(root: Path, underlying: str, expiry: date) -> Path:
    return root / underlying / f"{expiry.isoformat()}.parquet"


def expiries(root: Path, underlying: str) -> list[date]:
    return sorted(
        date.fromisoformat(p.stem) for p in (root / underlying).glob("????-??-??.parquet")
    )


def _trusted(r: httpx.Request) -> None:
    host = r.url.host
    if r.url.scheme != "https" or not any(
        host == h or (h.startswith(".") and host.endswith(h)) for h in HOSTS
    ):
        raise HistError(f"refused redirect to {host}")


def client(transport: httpx.BaseTransport | None = None) -> httpx.Client:
    return httpx.Client(
        timeout=httpx.Timeout(60, connect=15),
        follow_redirects=True,
        max_redirects=4,
        transport=transport,
        event_hooks={"request": [_trusted]},
    )


def listing(c: httpx.Client, underlying: str) -> list[Remote]:
    url = f"{HUB}/api/datasets/{DATASET}/tree/{REVISION}/options/{underlying}"
    r = c.get(url, params={"recursive": "true", "limit": 1000})
    r.raise_for_status()
    out = []
    for e in TypeAdapter(list[_Entry]).validate_json(r.content):
        m = _NAME.match(e.path)
        if m and e.lfs and m.group(1) == underlying:
            out.append(
                Remote(
                    underlying=underlying,
                    expiry=date.fromisoformat(m.group(2)),
                    path=e.path,
                    sha256=e.lfs.oid,
                    size=e.lfs.size,
                )
            )
    if not out:
        raise HistError(f"no files listed for {underlying}")
    return sorted(out, key=lambda x: x.expiry)


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def download(
    c: httpx.Client, x: Remote, root: Path, sleep: Callable[[float], None] = time.sleep
) -> str:
    """``kept`` (already here and intact) or ``new``. The file appears only when it is complete."""
    dst = file_for(root, x.underlying, x.expiry)
    if dst.exists() and dst.stat().st_size == x.size and sha256(dst) == x.sha256:
        return "kept"
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(".part")
    url = f"{HUB}/datasets/{DATASET}/resolve/{REVISION}/{x.path}"
    for n in range(TRIES):
        try:
            got = 0
            with c.stream("GET", url) as r, tmp.open("wb") as f:
                r.raise_for_status()
                for chunk in r.iter_bytes(1 << 18):
                    got += len(chunk)
                    if got > x.size:
                        raise HistError(f"{x.path}: larger than announced")
                    f.write(chunk)
            if sha256(tmp) != x.sha256:
                raise HistError(f"{x.path}: checksum differs")
            tmp.replace(dst)
            return "new"
        except httpx.HTTPError as e:
            tmp.unlink(missing_ok=True)
            if n == TRIES - 1:
                raise HistError(f"{x.path}: {type(e).__name__}") from e
            sleep(5 * 2**n)
        except HistError:
            tmp.unlink(missing_ok=True)
            raise
    raise AssertionError("unreachable")


def fetch(
    data_dir: Path,
    underlyings: Sequence[str] = UNDERLYINGS,
    transport: httpx.BaseTransport | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, Any]:
    """Download what is missing. Safe to repeat; one bad file does not stop the others."""
    root = folder(data_dir)
    out: dict[str, Any] = {"new": 0, "kept": 0, "failed": []}
    files: dict[str, Any] = {}

    def one(x: Remote, c: httpx.Client) -> tuple[Remote, str]:
        try:
            return x, download(c, x, root, sleep)
        except HistError as e:
            return x, f"failed: {e}"

    with client(transport) as c:
        todo = [x for u in underlyings for x in listing(c, u)]
        with ThreadPoolExecutor(WORKERS) as pool:
            for i, (x, res) in enumerate(pool.map(partial(one, c=c), todo), 1):
                if res.startswith("failed"):
                    out["failed"].append(res)
                    continue
                out[res] += 1
                files[x.path] = {"sha256": x.sha256, "size": x.size}
                if i % 25 == 0:
                    log.info("option history: %d of %d files", i, len(todo))
    root.mkdir(parents=True, exist_ok=True)
    (root / "SOURCE.json").write_text(
        json.dumps(
            {
                "dataset": DATASET,
                "revision": REVISION,
                "licence": LICENCE,
                "checked_at": datetime.now(UTC).isoformat(),
                "files": files,
            },
            indent=1,
        )
    )
    return out

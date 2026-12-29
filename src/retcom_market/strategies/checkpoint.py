"""Per-window checkpoints for walk-forward backtests (market-intelligence Phase 5).

A walk-forward run can take hours on this machine; a worker restart used to start it again
from the first window. After each window the chosen parameters, the in-sample score and every
variant's out-of-sample trades are written to one JSON file (atomic replace). A rerun with the
*same inputs* skips the finished windows and gives the same result as an uninterrupted run.

"Same inputs" is a SHA-256 key over the strategy id, the parameter grid, the dates and window
sizes, the execution model, the rules and a fingerprint of the daily/index bars, fundamentals
identity, universe and news count. Any change gives a new key, so stale results are never mixed
in. The fingerprint cannot see minute bars (they load lazily), so minute strategies are
checkpointed only when the caller names an immutable dataset (``data_id``, a snapshot id).

The file is our own output, but it is still read as untrusted JSON: anything that does not
parse into exactly the expected shapes is ignored and the run starts fresh.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import os
from collections.abc import Mapping, Sequence
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from retcom_market.advisor.indicators import Bar
from retcom_market.strategies import engine

VERSION = 3
SAMPLE_STRIDE = 50  # closes sampled per series for the fingerprint (plus first/last/count)
_TRADE_FIELDS = tuple(f.name for f in dataclasses.fields(engine.TradeRecord))


def _series(bars: Sequence[Bar]) -> list[str]:
    if not bars:
        return ["0"]
    return [
        str(len(bars)),
        bars[0].ts.isoformat(),
        bars[-1].ts.isoformat(),
        *(str(b.close) for b in bars[::SAMPLE_STRIDE]),
        str(bars[-1].close),
    ]


def data_fingerprint(data: engine.Dataset) -> str:
    h = hashlib.sha256()
    for name, m in (("daily", data.daily), ("index", data.index)):
        for sym in sorted(m):
            h.update(json.dumps([name, sym, *_series(m[sym])]).encode())
    h.update(
        json.dumps(
            {
                "fund_meta": data.fundamentals_meta,
                "fund_mode": data.fundamentals_mode,
                "fund_max_age": data.fundamentals_max_age_days,
                "fund_symbols": sorted(data.fundamentals),
                "news": len(data.news),
                "news_mode": data.news_mode,
                "universe": [list(u) for u in data.universe],
                "universe_source": data.universe_source,
                "lots": sorted(data.lots.items()),
            },
            sort_keys=True,
            default=str,
        ).encode()
    )
    return h.hexdigest()


def run_key(
    strategy_id: str,
    cands: Sequence[Mapping[str, Decimal]],
    start: date,
    end: date,
    sizes: tuple[int, int, int],
    execution: Mapping[str, Any],
    rules_json: str,
    data_fp: str,
) -> str:
    body = {
        "v": VERSION,
        "strategy": strategy_id,
        "cands": [{k: str(v) for k, v in sorted(c.items())} for c in cands],
        "start": start.isoformat(),
        "end": end.isoformat(),
        "sizes": list(sizes),
        "execution": execution,
        "rules": hashlib.sha256(rules_json.encode()).hexdigest(),
        "data": data_fp,
    }
    return hashlib.sha256(json.dumps(body, sort_keys=True, default=str).encode()).hexdigest()


def trade_out(t: engine.TradeRecord) -> dict[str, Any]:
    return t.as_dict()


def trade_in(d: Any) -> engine.TradeRecord:
    if not isinstance(d, dict) or tuple(sorted(d)) != tuple(sorted(_TRADE_FIELDS)):
        raise ValueError("trade fields")
    return engine.TradeRecord(
        strategy_id=str(d["strategy_id"]),
        symbol=str(d["symbol"]),
        day=date.fromisoformat(d["day"]),
        side=str(d["side"]),
        entry_at=datetime.fromisoformat(d["entry_at"]),
        exit_at=datetime.fromisoformat(d["exit_at"]),
        exit_reason=str(d["exit_reason"]),
        entry=Decimal(d["entry"]),
        exit=Decimal(d["exit"]),
        r=Decimal(d["r"]),
        net=Decimal(d["net"]),
        synthetic=bool(d["synthetic"]),
        reasons=tuple(str(x) for x in d["reasons"]),
        charges=Decimal(d["charges"]),
    )


@dataclasses.dataclass
class WindowDone:
    best: dict[str, Decimal]
    best_e: float | None  # None: no variant had enough in-sample trades
    best_trades: int
    test: list[list[engine.TradeRecord]]  # out-of-sample trades per variant (grid order)


class Checkpoint:
    def __init__(self, directory: Path, key: str, label: str) -> None:
        self.key = key
        self.path = directory / f"{label}-{key[:16]}.json"

    def load(self, n_variants: int) -> dict[int, WindowDone]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if raw.get("key") != self.key or raw.get("v") != VERSION:
                return {}
            out: dict[int, WindowDone] = {}
            for i, w in raw["windows"].items():
                test = [[trade_in(t) for t in v] for v in w["test"]]
                if len(test) != n_variants:
                    return {}
                e = w["best_e"]
                out[int(i)] = WindowDone(
                    {str(k): Decimal(v) for k, v in w["best"].items()},
                    None if e is None else float(e),
                    int(w["best_trades"]),
                    test,
                )
            return out
        except (OSError, ValueError, KeyError, TypeError, AttributeError, InvalidOperation):
            return {}

    def save(self, done: Mapping[int, WindowDone]) -> None:
        body = {
            "v": VERSION,
            "key": self.key,
            "windows": {
                str(i): {
                    "best": {k: str(v) for k, v in w.best.items()},
                    "best_e": w.best_e,
                    "best_trades": w.best_trades,
                    "test": [[trade_out(t) for t in v] for v in w.test],
                }
                for i, w in sorted(done.items())
            },
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(body), encoding="utf-8")
        os.replace(tmp, self.path)

    def clear(self) -> None:
        self.path.unlink(missing_ok=True)

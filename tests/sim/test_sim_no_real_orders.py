"""Guard: Retcom never places real broker orders (backend/docs/paper-trading/SMARTAPI-NOTES.md).

Fails if any source file in this repo or in backend/ references a broker order, GTT or
position-conversion endpoint.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FORBIDDEN = re.compile(
    r"(placeOrder|modifyOrder|cancelOrder|convertPosition|order/v1/|gtt/v1/|/orders/regular"
    r"|kite\.place_order|smartConnect|SmartConnect)",
)
ALLOW = {"test_sim_no_real_orders.py"}


def _sources() -> list[Path]:
    roots = [ROOT / "src", ROOT.parent / "backend" / "src"]
    return [p for r in roots if r.exists() for p in r.rglob("*.py") if p.name not in ALLOW]


def test_no_broker_order_endpoints_in_code() -> None:
    hits = []
    for p in _sources():
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if FORBIDDEN.search(line):
                hits.append(f"{p}:{n}: {line.strip()}")
    assert hits == [], "real-order endpoint referenced:\n" + "\n".join(hits)

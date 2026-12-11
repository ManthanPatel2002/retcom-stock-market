"""The 15-night plan (docs/data/BACKFILL-15Y-PLAN.md §4) as data. Pure: no I/O.

A night is a list of tasks; a task = (universe, interval, years). ``years=None`` means the full
daily history (2000 -> today). The runner plans the next night as soon as the current one has no
pending jobs, so a fast night rolls straight into the next and a slow one spills over.
"""

from __future__ import annotations

from dataclasses import dataclass

LAST_YEAR = 2026  # year the plan was made; later years come from the daily incremental update
FIRST_STOCK_1M = 2017
FIRST_INDEX_1M = 2015
LAST_NIGHT = 15

# Universes (resolved in store.universe):
#   eq_all   all NSE equity series (EQ/BE/BZ/SM/ST) seen in the master
#   idx_all  all NSE + BSE indices
#   idx_key  key indices for 1-minute history (KEY_INDICES)
#   n500     Nifty 500 (imported list, else top 500 by traded value)
#   rest     eq_all minus n500
#   delisted securities no longer in the master
# Securities already covered by the md-bulk Parquet download are excluded from API work and
# imported from its files instead (store.import_lake).
UNIVERSES = ("eq_all", "idx_all", "idx_key", "n500", "rest", "delisted")


@dataclass(frozen=True)
class Task:
    universe: str
    interval: str  # ONE_DAY | ONE_MINUTE
    years: tuple[int, ...] | None = None


def _yrs(*ys: int) -> tuple[int, ...]:
    return tuple(ys)


NIGHTS: dict[int, tuple[Task, ...]] = {
    1: (
        Task("eq_all", "ONE_DAY"),
        Task("idx_all", "ONE_DAY"),
        Task("idx_key", "ONE_MINUTE", tuple(range(LAST_YEAR, FIRST_INDEX_1M - 1, -1))),
    ),
    2: (Task("n500", "ONE_MINUTE", _yrs(2026, 2025)),),
    3: (Task("n500", "ONE_MINUTE", _yrs(2024, 2023)),),
    4: (Task("n500", "ONE_MINUTE", _yrs(2022, 2021)),),
    5: (Task("n500", "ONE_MINUTE", _yrs(2020, 2019)),),
    6: (Task("n500", "ONE_MINUTE", _yrs(2018, 2017)),),
    7: (
        Task("delisted", "ONE_DAY"),
        Task("delisted", "ONE_MINUTE", tuple(range(LAST_YEAR, FIRST_STOCK_1M - 1, -1))),
    ),
    8: (Task("rest", "ONE_MINUTE", _yrs(2026)),),
    9: (Task("rest", "ONE_MINUTE", _yrs(2025)),),
    10: (Task("rest", "ONE_MINUTE", _yrs(2024)),),
    11: (Task("rest", "ONE_MINUTE", _yrs(2023)),),
    12: (Task("rest", "ONE_MINUTE", _yrs(2022)),),
    13: (Task("rest", "ONE_MINUTE", _yrs(2021, 2020)),),
    14: (Task("rest", "ONE_MINUTE", _yrs(2019, 2018, 2017)),),
    15: (),  # retry every failed job; final report
}

# Angel master symbols (md.instruments.symbol, case-insensitive) of the key indices for 1m.
KEY_INDICES = (
    "Nifty 50",
    "Nifty Bank",
    "Nifty Fin Service",
    "NIFTY MID SELECT",
    "Nifty Next 50",
    "Nifty 100",
    "Nifty 500",
    "NIFTY MIDCAP 100",
    "NIFTY SMLCAP 100",
    "Nifty IT",
    "India VIX",
    "SENSEX",
)


def periods(task: Task) -> list[str]:
    """Job periods for a task: 'all' for full daily history, else the years as strings."""
    if task.years is None:
        return ["all"]
    return [str(y) for y in task.years]


def is_valid_night(n: int) -> bool:
    return n in NIGHTS

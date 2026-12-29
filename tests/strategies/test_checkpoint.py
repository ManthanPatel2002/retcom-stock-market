"""Per-window walk-forward checkpoints: a resumed run equals an uninterrupted one; any change
to the inputs, or a damaged file, starts fresh."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest
from test_engine import RULES, Toy, data_up

from retcom_market.strategies import checkpoint as ckpt
from retcom_market.strategies import engine, evaluate

START, END, SIZES = date(2023, 1, 10), date(2023, 6, 1), (40, 20, 7)


def key(data: engine.Dataset, end: date = END) -> str:
    return ckpt.run_key("toy", evaluate.grid(Toy()), START, END if end == END else end, SIZES,
                        engine.LEGACY.describe(), RULES.model_dump_json(),
                        ckpt.data_fingerprint(data))  # fmt: skip


def wf(data: engine.Dataset, cp: ckpt.Checkpoint | None) -> evaluate.WalkForward:
    return evaluate.walk_forward(Toy(), data, RULES, START, END, *SIZES, checkpoint=cp)


def summary(w: evaluate.WalkForward) -> tuple[object, ...]:
    return (w.windows, [t.as_dict() for t in w.oos_trades], w.is_expectancy, w.oos_expectancy,
            w.wfe, w.chosen, w.pbo)  # fmt: skip


class Crash(Exception):
    pass


def test_resume_after_a_crash_matches_an_uninterrupted_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = data_up()
    plain = wf(data, None)
    assert len(plain.windows) >= 2
    cp = ckpt.Checkpoint(tmp_path, key(data), "toy")
    real_save, calls = ckpt.Checkpoint.save, []

    def crash_after_first(self: ckpt.Checkpoint, done: dict[int, ckpt.WindowDone]) -> None:
        real_save(self, done)
        calls.append(1)
        raise Crash  # the worker died right after window 0 was written

    monkeypatch.setattr(ckpt.Checkpoint, "save", crash_after_first)
    with pytest.raises(Crash):
        wf(data, cp)
    monkeypatch.setattr(ckpt.Checkpoint, "save", real_save)
    assert cp.path.is_file() and len(json.loads(cp.path.read_text())["windows"]) == 1
    resumed = wf(data, cp)
    assert resumed.resumed_windows == 1
    assert summary(resumed) == summary(plain)
    assert not cp.path.exists()  # removed once the run completed


def test_changed_inputs_change_the_key(tmp_path: Path) -> None:
    data = data_up()
    k = key(data)
    assert key(data_up()) == k  # same inputs, same key
    sym = next(iter(data.daily))
    bars = list(data.daily[sym])
    bars[-1] = replace(bars[-1], close=bars[-1].close + 1)
    other = replace(data, daily={**data.daily, sym: bars})
    assert key(other) != k  # new bars
    assert key(data, end=date(2023, 5, 1)) != k  # other dates
    assert key(replace(data, universe_source="other")) != k


def test_wrong_key_or_damaged_file_is_ignored(tmp_path: Path) -> None:
    data = data_up()
    cp = ckpt.Checkpoint(tmp_path, key(data), "toy")
    cp.path.write_text("{not json")
    assert cp.load(3) == {}
    cp.path.write_text(json.dumps({"v": ckpt.VERSION, "key": "other", "windows": {}}))
    assert cp.load(3) == {}
    good = wf(data, None)
    trade = good.oos_trades[0].as_dict()
    bad = {"v": ckpt.VERSION, "key": cp.key, "windows": {"0": {
        "best": {"hold": "2"}, "best_e": 0.5, "best_trades": 3,
        "test": [[{**trade, "evil": 1}], [], []]}}}  # fmt: skip
    cp.path.write_text(json.dumps(bad))
    assert cp.load(3) == {}  # unexpected trade field
    bad["windows"]["0"]["test"] = [[trade], []]  # type: ignore[index]
    cp.path.write_text(json.dumps(bad))
    assert cp.load(3) == {}  # wrong number of variants
    bad["windows"]["0"]["test"] = [[trade], [], []]  # type: ignore[index]
    cp.path.write_text(json.dumps(bad))
    got = cp.load(3)
    assert got[0].test[0][0] == good.oos_trades[0] and got[0].best_e == 0.5

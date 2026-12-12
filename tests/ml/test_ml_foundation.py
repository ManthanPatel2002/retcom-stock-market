"""ML foundation on synthetic data: point-in-time features, labels, purged splits, leakage
detection, metrics, baselines, JSON-only registry, experiment manifest."""

from __future__ import annotations

import json
import math
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal as D
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from retcom_market.advisor.indicators import Bar
from retcom_market.ml import baselines, experiment, features, labels, leakage, metrics, splits
from retcom_market.ml.registry import ModelRegistry, ModelRegistryError

IST = ZoneInfo("Asia/Kolkata")


def series(n: int, f, start: date = date(2024, 1, 1)) -> list[Bar]:
    out, d = [], start
    while len(out) < n:
        if d.weekday() < 5:
            c = D(str(round(f(len(out)), 2)))
            ts = datetime.combine(d, time(0, 0), IST).astimezone(UTC)
            out.append(Bar(ts, c, c + 1, c - 1, c, 1000 + len(out)))
        d += timedelta(days=1)
    return out


SER = {
    "AAA": series(200, lambda i: 100 + 10 * math.sin(i / 7)),
    "BBB": series(200, lambda i: 50 + i * 0.1),
}
DAYS = [features.ist_day(b) for b in SER["AAA"]]


def test_features_never_see_a_later_session() -> None:
    rows = features.build(SER, DAYS[60:70])
    assert rows and all(r.last_input_day <= r.day for r in rows)
    r = next(x for x in rows if x.symbol == "BBB" and x.day == DAYS[60])
    c = [float(b.close) for b in SER["BBB"][:61]]
    assert r.values["ret_5"] == pytest.approx(c[-1] / c[-6] - 1)
    fs = features.feature_set()
    assert fs["sha256"] == features.feature_set()["sha256"] and len(fs["features"]) == 5
    # same code, different window: a different identity
    assert (
        features.Feature("a", 1, 6, features.ret(5)).identity()
        != features.Feature("a", 1, 6, features.ret(6)).identity()
    )


def test_labels_start_after_the_decision_and_include_costs() -> None:
    spec = labels.LabelSpec("forward_return", horizon=5, cost=0.002)
    lbs = labels.make(SER, DAYS[:150], spec)
    assert all(lb.start > lb.day for lb in lbs)
    lb = next(x for x in lbs if x.symbol == "BBB" and x.day == DAYS[10])
    b = SER["BBB"]
    assert lb.value == pytest.approx(float(b[15].close) / float(b[11].open) - 1 - 0.002)
    assert not [x for x in labels.make(SER, DAYS[-3:], spec)]  # no future: no label
    tb = labels.make(SER, DAYS[:150], labels.LabelSpec("triple_barrier", 10, up=0.02, down=0.02))
    assert {x.value for x in tb} <= {-1.0, 0.0, 1.0} and all(x.end >= x.start for x in tb)


def test_walk_forward_is_chronological_purged_and_embargoed() -> None:
    lbs = labels.make(SER, DAYS[:180], labels.LabelSpec("forward_return", horizon=10))
    folds = splits.walk_forward(lbs, test_days=30, min_train_days=90, embargo_days=5)
    assert folds and all(f.purged > 0 for f in folds)  # 10-day labels touch each test start
    assert leakage.check_folds(lbs, folds) == []
    kf = splits.purged_kfold(lbs, k=4, embargo_days=5)
    assert len(kf) == 4 and leakage.check_folds(lbs, kf, chronological=False) == []
    assert any(f.embargoed > 0 for f in kf[:-1])


def test_leaks_are_caught() -> None:
    lbs = labels.make(SER, DAYS[:180], labels.LabelSpec("forward_return", horizon=10))
    naive = [splits.Fold(tuple(range(0, 200)), tuple(range(150, 250)), DAYS[60], DAYS[90], 0, 0)]
    assert any("train and test" in p for p in leakage.check_folds(lbs, naive))
    rows = features.build(SER, DAYS[:180])
    planted = [
        features.Row(r.symbol, r.day, {**r.values, "future": by}, r.last_input_day)
        for r in rows
        if (by := {(x.symbol, x.day): x.value for x in lbs}.get((r.symbol, r.day))) is not None
    ]
    assert any("future" in p for p in leakage.check_feature_label_ic(planted, lbs))
    late = [features.Row("AAA", DAYS[5], {}, DAYS[6])]
    assert leakage.check_point_in_time(late, [])


def test_metrics_on_known_values() -> None:
    y, p = [1, 1, -1, -1], [0.9, 0.6, 0.4, 0.1]
    assert metrics.auc(y, p) == 1.0 and metrics.auc([1, 1], [0.1, 0.2]) is None
    assert metrics.brier(y, p) == pytest.approx((0.01 + 0.16 + 0.16 + 0.01) / 4)
    assert metrics.log_loss(y, p) == pytest.approx(
        -(math.log(0.9) + math.log(0.6) + math.log(0.6) + math.log(0.9)) / 4
    )
    c = metrics.classification(y, [1, -1, 1, -1])
    assert c["precision"] == 0.5 and c["recall"] == 0.5 and c["accuracy"] == 0.5
    assert metrics.spearman([1, 2, 3, 4], [10, 20, 30, 40]) == pytest.approx(1.0)
    assert metrics.expected_calibration_error([1, -1], [1.0, 0.0]) == 0.0
    same = [i / 100 for i in range(100)]
    assert metrics.drift(same, same)["major_shift"] is False
    assert metrics.drift(same, [x + 5 for x in same])["major_shift"] is True


def test_baselines_need_no_fitting_and_repeat() -> None:
    assert baselines.prior([1, -1, 1, 1], 2) == [0.75, 0.75]
    assert baselines.majority([1, -1, -1], 1) == [-1]
    assert baselines.coin(3, seed=7) == baselines.coin(3, seed=7)


def test_registry_is_json_only_write_once_and_research_only(tmp_path: Path) -> None:
    reg = ModelRegistry(tmp_path)
    kw = dict(
        params={"w": [0.1]},
        feature_set={"sha256": "x"},
        label={"kind": "fr"},
        experiment_id="sha256:e",
        metrics={"auc": 0.5},
        created_at="2026-12-12T00:00:00Z",
    )
    sha = reg.register("ret_probe", "1", **kw)
    assert sha.startswith("sha256:") and reg.load("ret_probe", "1")["status"] == "research"
    with pytest.raises(ModelRegistryError, match="never replaced"):
        reg.register("ret_probe", "1", **kw)
    with pytest.raises(ModelRegistryError, match="not plain JSON"):
        reg.register("ret_probe", "2", **{**kw, "params": {"w": object()}})
    with pytest.raises(ModelRegistryError, match="not plain JSON"):
        reg.register("ret_probe", "3", **{**kw, "metrics": {"auc": float("nan")}})
    p = tmp_path / "ret_probe" / "1.json"
    raw = json.loads(p.read_text())
    raw["artifact"]["status"] = "production"
    p.write_text(json.dumps(raw))
    with pytest.raises(ModelRegistryError):
        reg.load("ret_probe", "1")
    with pytest.raises(ModelRegistryError):
        reg.register("../etc", "1", **kw)
    assert reg.versions("ret_probe") == ["1"]


def test_experiment_manifest_names_its_gaps() -> None:
    kw = dict(
        universe={"survivorship_biased": True},
        feature_set=features.feature_set(),
        label={"kind": "fr"},
        splits={"folds": []},
        seed=7,
        baselines={},
        metrics={},
        code={"commit": "c"},
        env={"python": "3"},
    )
    m = experiment.manifest(dataset={"snapshot": None}, leakage={"folds": []}, **kw)
    assert m["trustworthy"] is False and "universe is survivorship-biased" in m["gaps"]
    ok = experiment.manifest(
        dataset={"snapshot": "sha256:s"},
        leakage={"folds": []},
        **{**kw, "universe": {"survivorship_biased": False}},
    )
    assert (
        ok["trustworthy"] is True
        and ok["id"]
        == experiment.manifest(
            dataset={"snapshot": "sha256:s"},
            leakage={"folds": []},
            **{**kw, "universe": {"survivorship_biased": False}, "code": {"commit": "other"}},
        )["id"]
    )  # the id is the experiment, not the checkout

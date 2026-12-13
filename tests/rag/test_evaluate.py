from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from retcom_market.rag.evaluate import (
    GoldenItem,
    GrepIndex,
    evaluate,
    load_golden,
    metrics,
    terms,
)

REPO = Path(__file__).resolve().parents[2]
GOLDEN = Path(__file__).with_name("golden.jsonl")


def test_metrics_math() -> None:
    runs = [(["a", "b", "c"], {"a"}), (["x", "b"], {"b"}), (["x", "y"], {"z"})]
    m = metrics(runs, k=2)
    assert m["n"] == 3
    assert m["recall_at_k"] == round(2 / 3, 4)
    assert m["mrr_at_10"] == round((1 + 0.5 + 0) / 3, 4)
    assert 0 < m["ndcg_at_k"] < 1
    assert metrics([], k=5)["recall_at_k"] == 0.0


def test_terms_drop_stopwords() -> None:
    assert terms("What is the RSI of TCS?") == ["rsi", "tcs"]


def test_grep_baseline_ranks_by_term_hits(tmp_path: Path) -> None:
    (tmp_path / "a.md").write_text("RSI RSI momentum\nrsi again")
    (tmp_path / "b.md").write_text("MACD only")
    (tmp_path / "README.md").write_text("RSI index page")
    gi = GrepIndex.build(tmp_path)
    assert gi.rank("explain rsi", 5) == ["knowledge/a.md"]


def test_evaluate_reports_systems_and_misses() -> None:
    gold = [
        GoldenItem(id="g1", q="rsi", expect=("a",)),
        GoldenItem(id="g2", q="macd", expect=("b",), style="keyword"),
    ]
    rep = evaluate(gold, {"perfect": lambda g, k: list(g.expect), "none": lambda g, k: []}, k=3)
    assert rep["systems"]["perfect"]["recall_at_k"] == 1.0
    assert rep["misses"]["none"] == ["g1", "g2"]
    assert set(rep["systems"]["perfect"]["by_style"]) == {"plain", "keyword"}


def test_golden_set_is_valid_and_points_to_real_files() -> None:
    gold = load_golden(GOLDEN)
    assert len(gold) >= 150
    assert len({g.id for g in gold}) == len(gold)
    for g in gold:
        for p in g.expect:
            assert (REPO / p).is_file(), (g.id, p)
    with pytest.raises(ValidationError):
        GoldenItem.model_validate({"id": "x1", "q": "rsi?", "expect": ["a"], "extra": 1})

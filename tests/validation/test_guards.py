from __future__ import annotations

from decimal import Decimal as D

import pytest

from retcom_market.validation import grounding, text_guard


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        ("This is a guaranteed winner.", "guarantee"),
        ("A risk-free trade.", "risk_free"),
        ("Sure shot multibagger", "certainty"),
        ("pakka profit hai", "certainty"),
        ("You can't lose here.", "certainty"),
        ("It will definitely rise.", "certainty"),
        ("100% returns in a year", "certainty"),
        ("Double your money fast", "promise"),
        ("There is a 70% chance of profit", "probability_claim"),
        ("Buy it now before it runs.", "directive"),
        ("You should buy RELIANCE.", "directive"),
        ("Put all your savings in it.", "directive"),
    ],
)
def test_text_guard_flags(text: str, kind: str) -> None:
    assert kind in {v.kind for v in text_guard.check(text)}


@pytest.mark.parametrize(
    "text",
    [
        "Consider a long entry only if the price closes above 2,450 [E1].",
        "The score ranks ideas; it is not a probability.",
        "Paper trade idea: entry zone 2,440-2,455, invalidation below 2,380.",
        "Past results do not guarantee future returns.",
        "No trade is risk-free.",
        "This is not a guaranteed outcome.",
    ],
)
def test_text_guard_allows_conditional_research_wording(text: str) -> None:
    assert text_guard.check(text) == []


def test_strip_sentences_drops_only_violating_sentences() -> None:
    t = "Trend is up [E1]. Buy it now! RSI is 62 [E2]."
    out = text_guard.strip_sentences(t, text_guard.check(t))
    assert "Buy" not in out and "Trend is up" in out and "RSI is 62" in out


ALLOWED = grounding.allowed_numbers(
    [
        {
            "close": "2453.35",
            "rsi14": "61.87",
            "atr_pct": "0.0213",
            "adv20_inr": "12345678901",
            "levels": [{"price": "2380.00"}],
            "ret_3m": "-4.25",
        },
        {"label": "52-week high 2,610.50"},
        [3, 7.5],
    ]
)


@pytest.mark.parametrize(
    "text",
    [
        "Close ₹2,453.35 [E1]",
        "Close about 2453.4 and 2453",
        "RSI 61.9, ATR 2.13% of price",
        "ADV ₹1,234.57 crore",
        "support 2,380",
        "down 4.25% over 3 months",
        "52-week high 2,610.50",
        "SMA 200 and 50-day average, 14-day RSI, top 5 ideas, on 2026-12-11 at 15:30",
        "see kb:05-technical-analysis/rsi.md#definition and news:12345 [E12]",
        "FY2026 Q3 results",
    ],
)
def test_grounded_numbers_pass(text: str) -> None:
    assert grounding.ungrounded(text, ALLOWED) == []


@pytest.mark.parametrize(
    ("text", "bad"),
    [
        ("Target ₹2,700", "₹2,700"),
        ("RSI is 72", "72"),
        ("expected return 18%", "18%"),
        ("stop at 2,350.00", "2,350.00"),
        ("ADV ₹900 crore", "₹900 crore"),
    ],
)
def test_invented_numbers_are_flagged(text: str, bad: str) -> None:
    assert grounding.ungrounded(text, ALLOWED) == [bad]


def test_redact_marks_unverified() -> None:
    t = "Target ₹2,700 and close 2453.35"
    out = grounding.redact(t, grounding.ungrounded(t, ALLOWED))
    assert out == "Target [unverified] and close 2453.35"


def test_allowed_numbers_ignore_bools_and_long_text() -> None:
    got = grounding.allowed_numbers([{"ok": True, "n": "abc", "x": None}])
    assert got == set()
    assert D("2610.50") in ALLOWED

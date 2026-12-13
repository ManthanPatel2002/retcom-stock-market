"""Phrase checks on the advisor's final text. Applied after the LLM: promises of returns, false
certainty, "probability of profit" claims and imperative trade directives are not allowed
(knowledge/20-recommendation-playbooks/recommendation-framework.md#4: a score is not a probability;
08-behaviour-and-compliance: no assured returns)."""

from __future__ import annotations

import re
from dataclasses import dataclass

_RULES: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (kind, re.compile(p, re.IGNORECASE))
    for kind, p in (
        ("guarantee", r"\bguarantee(?:d|s)?\b"),
        ("risk_free", r"\brisk[- ]?free\b"),
        ("certainty", r"\bsure[- ]?shot\b|\bpakka\s+(?:profit|return|munafa)\b"),
        ("certainty", r"\b(?:can(?:no|')?t|won'?t|will\s+not)\s+(?:lose|go\s+wrong|fail)\b"),
        ("certainty", r"\bwill\s+(?:definitely|surely|certainly)\b"),
        ("certainty", r"\b100\s?%\s+(?:profit|returns?|accura(?:te|cy)|sure|safe|certain)\b"),
        ("promise", r"\bdouble\s+your\s+money\b|\bassured\s+returns?\b"),
        ("probability_claim", r"\b\d{1,3}(?:\.\d+)?\s?%\s+(?:chance|probability|likelihood)\b"),
        ("probability_claim", r"\b(?:chance|probability)\s+of\s+(?:profit|success|winning)\b"),
        (
            "directive",
            r"\b(?:buy|sell|short)\s+(?:it\s+|this\s+|these\s+|now\s+)?"
            r"(?:now|immediately|right\s+away|at\s+market)\b",
        ),
        (
            "directive",
            r"\byou\s+(?:should|must|need\s+to|have\s+to)\s+"
            r"(?:buy|sell|short|exit|invest|go\s+long)\b",
        ),
        ("directive", r"\bput\s+all\s+(?:your\s+)?(?:money|capital|savings)\b|\ball[- ]in\b"),
    )
)
_SENTENCE = re.compile(r"[^.!?\n]+[.!?]?")


@dataclass(frozen=True)
class Violation:
    kind: str
    text: str
    start: int
    end: int


_NEGATED_KINDS = frozenset({"guarantee", "risk_free", "promise"})
_NEGATION = re.compile(
    r"\b(?:not|no|never|nothing\s+is|isn't|aren't|doesn't|don't|cannot)\b\W*"
    r"(?:\w+\W+){0,2}$",
    re.IGNORECASE,
)


def check(text: str) -> list[Violation]:
    """Violations in reading order. Negated disclaimers ("does not guarantee", "is not
    risk-free") are allowed for the guarantee/risk-free/promise kinds."""
    out = [
        Violation(kind, m.group(0), m.start(), m.end())
        for kind, rx in _RULES
        for m in rx.finditer(text)
        if not (
            kind in _NEGATED_KINDS and _NEGATION.search(text[max(0, m.start() - 30) : m.start()])
        )
    ]
    return sorted(out, key=lambda v: v.start)


def strip_sentences(text: str, violations: list[Violation]) -> str:
    """Drop every sentence that contains a violation (last-resort fallback after one retry)."""
    if not violations:
        return text
    keep: list[str] = []
    for m in _SENTENCE.finditer(text):
        if not any(m.start() <= v.start < m.end() for v in violations):
            keep.append(m.group(0))
    return "".join(keep).strip()

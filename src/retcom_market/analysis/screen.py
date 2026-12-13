"""Long-term ("multibagger" candidate) screen, from
knowledge/03-fundamental-analysis/screening-checklist.md (Stage 1 hard filters, Stage 2 quality
0-10, Stage 3 valuation 0-5, final = 0.6 x quality + 0.4 x valuation).

Honest limits, reported with every result:
- Rules whose inputs we do not hold (pledge, surveillance lists, auditor remarks, promoter holding
  trend, receivable days, EV/EBITDA, FCF, DCF, P/E history) are "not checked": they lower the
  coverage and are never scored as zero or as passed. A missing input is "unknown"; a negative or
  zero base (e.g. losses) is data and fails the rule.
- Annual data (about 4 years from the fundamentals file), so 5-year rules use the available span.
- Universe = symbols in today's fundamentals file: survivorship bias (failed companies are absent).
- A screen is a research shortlist ranked by a score that is NOT a probability or a forecast."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from statistics import median
from typing import Any, Literal

from retcom_market.advisor.indicators import Bar
from retcom_market.advisor.scan import adv_inr
from retcom_market.analysis import config as acfg
from retcom_market.fundamentals.metrics import cagr, num

D = Decimal
Status = Literal["pass", "fail", "unknown"]
QUALITY_MAX, VALUATION_MAX = 10, 5
NOT_CHECKED = (
    "H2 surveillance (ASM/GSM/ESM)",
    "H3 promoter pledge",
    "H4 auditor remarks",
    "promoter holding trend (1 quality point)",
    "receivable days trend (1 quality point)",
    "P/E vs own 10-year median (1 valuation point)",
    "EV/EBITDA vs sector (1 valuation point)",
    "FCF yield (1 valuation point)",
    "DCF margin of safety (1 valuation point)",
)
CAVEATS = (
    "Survivorship bias: only companies listed today are screened.",
    "Annual data covers about 4 years; the checklist's 5-year rules use the available span.",
    "The score ranks a research shortlist. It is not a probability or a return forecast.",
)


def _q(x: Decimal | None, p: str = "0.01") -> Decimal | None:
    return None if x is None else x.quantize(D(p), ROUND_HALF_UP)


@dataclass
class Rule:
    id: str
    status: Status
    points: int  # points available
    earned: int
    value: Decimal | None = None
    note: str = ""


@dataclass
class Candidate:
    symbol: str
    ranked: bool
    score: Decimal | None
    coverage: Decimal
    quality: tuple[int, int]  # earned, known max
    valuation: tuple[int, int]
    hard_filters: list[Rule]
    rules: list[Rule]
    metrics: dict[str, Decimal | None]
    period_end: str | None
    excluded_by: list[str] = field(default_factory=list)
    success_conditions: list[str] = field(default_factory=list)
    failure_conditions: list[str] = field(default_factory=list)
    scenarios: dict[str, str] = field(default_factory=dict)
    sources: list[str] = field(default_factory=list)


@dataclass
class ScreenResult:
    as_of: date
    universe: int
    ranked: list[Candidate]
    unranked: list[Candidate]
    excluded: list[Candidate]
    not_checked: tuple[str, ...] = NOT_CHECKED
    caveats: tuple[str, ...] = CAVEATS


def _rule(
    rid: str, ok: bool | None, points: int, value: Decimal | None = None, note: str = ""
) -> Rule:
    if ok is None:
        return Rule(rid, "unknown", points, 0, value, note)
    return Rule(rid, "pass" if ok else "fail", points, points if ok else 0, value, note)


def _max_drawdown_pct(closes: Sequence[Decimal]) -> Decimal | None:
    if len(closes) < 2:
        return None
    peak, worst = closes[0], D(0)
    for c in closes:
        peak = max(peak, c)
        worst = max(worst, (peak - c) / peak * 100)
    return _q(worst)


def _ret(closes: Sequence[Decimal], n: int) -> Decimal | None:
    if len(closes) <= n or closes[-n - 1] <= 0:
        return None
    return (closes[-1] / closes[-n - 1] - 1) * 100


def evaluate(
    symbol: str,
    rows: Sequence[Mapping[str, Any]],
    bars: Sequence[Bar],
    index_bars: Sequence[Bar] | None,
    today: date,
    cfg: acfg.ScreenCfg,
    sources: Sequence[str] = (),
) -> Candidate:
    filed = sorted((r for r in rows if r["filed_on"] <= today), key=lambda r: str(r["period_end"]))
    filed = filed[-5:]
    closes = [b.close for b in bars]
    price = closes[-1] if closes else None
    if not filed:
        return Candidate(
            symbol,
            False,
            None,
            D(0),
            (0, 0),
            (0, 0),
            [],
            [],
            {},
            None,
            excluded_by=["no filed annual results"],
            sources=list(sources),
        )
    last, first = filed[-1], filed[0]
    n, span = len(filed), len(filed) - 1
    g = {
        k: num(last, k)
        for k in ("pat_cr", "shares_cr", "equity_cr", "total_debt_cr", "ebit_cr", "interest_cr")
    }
    eps = g["pat_cr"] / g["shares_cr"] if g["pat_cr"] is not None and g["shares_cr"] else None
    mcap = price * g["shares_cr"] if price is not None and g["shares_cr"] is not None else None
    adv = adv_inr(bars, 20) if len(bars) >= 20 else None
    cfos = [num(r, "cfo_cr") for r in filed]
    hard = [
        _rule(
            "H1 market cap",
            None if mcap is None else mcap >= cfg.min_market_cap_cr,
            0,
            _q(mcap),
            "₹ crore",
        ),
        _rule("H5 20-day ADV", None if adv is None else adv >= cfg.min_adv_inr, 0, _q(adv), "₹"),
        _rule(
            "H6 positive CFO",
            None
            if n < cfg.min_years or None in cfos
            else sum(1 for c in cfos if c is not None and c > 0) >= n - 1,
            0,
            D(n),
            "years with CFO > 0 out of the available years",
        ),
    ]
    roces = []
    for r in filed:
        e, d, eb = num(r, "equity_cr"), num(r, "total_debt_cr"), num(r, "ebit_cr")
        if e is not None and d is not None and eb is not None and e + d > 0:
            roces.append(eb / (e + d) * 100)
    roce_med = D(str(median(roces))) if len(roces) >= cfg.min_years else None
    de = None
    if g["total_debt_cr"] is not None and g["equity_cr"] is not None and g["equity_cr"] > 0:
        de = g["total_debt_cr"] / g["equity_cr"]
    de_ok: bool | None = None
    if g["total_debt_cr"] == 0:
        de_ok = True
    elif de is not None:
        de_ok = de <= cfg.debt_equity_max
    ic_ok: bool | None = None
    ic = None
    if g["interest_cr"] == 0:
        ic_ok = True
    elif g["interest_cr"] is not None and g["ebit_cr"] is not None:
        ic = g["ebit_cr"] / g["interest_cr"]
        ic_ok = ic >= cfg.interest_cover_min

    def growth(k: str, minimum: Decimal) -> tuple[Decimal | None, bool | None]:
        a, b = num(last, k), num(first, k)
        if span < cfg.min_years or a is None or b is None:
            return None, None
        c = cagr(a, b, span)
        if c is None:
            return None, False  # zero or negative base (e.g. a loss year): data, the rule fails
        return c, c >= minimum

    rev_c, rev_ok = growth("revenue_cr", cfg.revenue_cagr_min)
    pat_c, pat_ok = growth("pat_cr", cfg.pat_cagr_min)
    pats = [num(r, "pat_cr") for r in filed]
    cp = None
    cp_ok: bool | None = None
    if n >= cfg.min_years and None not in cfos and None not in pats:
        sp = sum((p for p in pats if p is not None), D(0))
        sc = sum((c for c in cfos if c is not None), D(0))
        cp = sc / sp if sp > 0 else None
        cp_ok = cp is not None and cp >= cfg.cfo_pat_sum_min
    pe = price / eps if price is not None and eps is not None and eps > 0 else None
    peg = pe / pat_c if pe is not None and pat_c is not None and pat_c > 0 else None
    peg_ok: bool | None = None
    if price is not None and eps is not None:
        peg_ok = peg is not None and peg <= cfg.peg_max
    rules = [
        _rule(
            "Q median ROCE",
            None if roce_med is None else roce_med >= cfg.roce_median_min,
            2,
            _q(roce_med),
            "%",
        ),
        _rule("Q debt/equity", de_ok, 1, _q(de), "x"),
        _rule("Q interest cover", ic_ok, 1, _q(ic), "x"),
        _rule("Q revenue CAGR", rev_ok, 1, _q(rev_c), f"% over {span} years"),
        _rule("Q PAT CAGR", pat_ok, 1, _q(pat_c), f"% over {span} years"),
        _rule("Q sum CFO / sum PAT", cp_ok, 2, _q(cp), "x"),
        _rule("V PEG", peg_ok, 1, _q(peg), "x (P/E / PAT CAGR)"),
    ]
    q_rules, v_rules = (
        [r for r in rules if r.id.startswith("Q")],
        [r for r in rules if r.id.startswith("V")],
    )
    q_known = sum(r.points for r in q_rules if r.status != "unknown")
    v_known = sum(r.points for r in v_rules if r.status != "unknown")
    q_earned, v_earned = sum(r.earned for r in q_rules), sum(r.earned for r in v_rules)
    coverage = _q(D(q_known + v_known) / (QUALITY_MAX + VALUATION_MAX)) or D(0)
    w_q = cfg.quality_weight if q_known else D(0)
    w_v = cfg.valuation_weight if v_known else D(0)
    score = None
    if w_q + w_v > 0:
        part_q = w_q * D(q_earned) / D(q_known) if q_known else D(0)
        part_v = w_v * D(v_earned) / D(v_known) if v_known else D(0)
        score = _q((part_q + part_v) / (w_q + w_v), "0.001")
    s0, s1 = num(first, "shares_cr"), g["shares_cr"]
    idx_ret = _ret([b.close for b in index_bars], 126) if index_bars else None
    own_ret = _ret(closes, 126)
    sma200 = sum(closes[-200:], D(0)) / 200 if len(closes) >= 200 else None
    metrics: dict[str, Decimal | None] = {
        "price": price,
        "market_cap_cr": _q(mcap),
        "adv20_inr": _q(adv),
        "pe": _q(pe),
        "median_roce_pct": _q(roce_med),
        "debt_equity": _q(de),
        "interest_cover": _q(ic),
        "revenue_cagr_pct": _q(rev_c),
        "pat_cagr_pct": _q(pat_c),
        "cfo_pat_sum": _q(cp),
        "peg": _q(peg),
        "dilution_pct": _q((s1 / s0 - 1) * 100) if s0 and s1 else None,
        "max_drawdown_pct": _max_drawdown_pct(closes),
        "rs_6m_vs_index_pct": _q(own_ret - idx_ret)
        if own_ret is not None and idx_ret is not None
        else None,
        "above_sma200": None if sma200 is None or price is None else D(int(price > sma200)),
    }
    excluded = [r.id for r in hard if r.status == "fail"]
    c = Candidate(
        symbol=symbol,
        ranked=not excluded and coverage >= cfg.min_coverage and score is not None,
        score=score,
        coverage=coverage,
        quality=(q_earned, q_known),
        valuation=(v_earned, v_known),
        hard_filters=hard,
        rules=rules,
        metrics=metrics,
        period_end=str(last["period_end"]),
        excluded_by=excluded,
        sources=list(sources),
    )
    c.success_conditions = [
        f"Revenue keeps growing at least {cfg.revenue_cagr_min}% a year.",
        f"Cash from operations stays at least {cfg.cfo_pat_sum_min}x profit.",
        f"Median ROCE stays at or above {cfg.roce_median_min}%.",
    ]
    c.failure_conditions = [
        "Two consecutive years of falling revenue or profit.",
        f"Debt/equity rises above {cfg.debt_equity_max} without matching growth.",
        "Operating cash flow turns negative, or large new share issues dilute holders.",
    ]
    if rev_c is not None:
        c.scenarios = {
            "bull": f"Growth continues near the past {span}-year revenue CAGR of {_q(rev_c)}% and "
            "the valuation holds.",
            "base": "Growth slows toward the industry rate; returns track earnings growth.",
            "bear": "Growth stalls or margins fall; the valuation multiple contracts.",
        }
    return c


def run(
    rows_by_symbol: Mapping[str, Sequence[Mapping[str, Any]]],
    bars_by_symbol: Mapping[str, Sequence[Bar]],
    index_bars: Sequence[Bar] | None,
    today: date,
    *,
    cfg: acfg.ScreenCfg | None = None,
    sources: Mapping[str, Sequence[str]] | None = None,
) -> ScreenResult:
    cfg = cfg or acfg.get().screen
    sources = sources or {}
    cands = [
        evaluate(s, rows, bars_by_symbol.get(s, ()), index_bars, today, cfg, sources.get(s, ()))
        for s, rows in sorted(rows_by_symbol.items())
    ]
    excluded = [c for c in cands if c.excluded_by]
    rest = [c for c in cands if not c.excluded_by]
    ranked = sorted(
        (c for c in rest if c.ranked),
        key=lambda c: (c.score or D(0), c.metrics.get("rs_6m_vs_index_pct") or D(0)),
        reverse=True,
    )
    return ScreenResult(
        as_of=today,
        universe=len(cands),
        ranked=ranked[: cfg.top_n],
        unranked=[c for c in rest if not c.ranked],
        excluded=excluded,
    )

"""Deterministic tagging: categories, impact, sectors and NSE symbols.

Rules come from knowledge/news/news-impact-playbook.md (§1 impact map, §7 scoring) and
knowledge/news/economic-calendar.md. They are [Strategy] choices: tune them on data.
"""

from __future__ import annotations

import csv
import io
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import timedelta
from importlib import resources
from pathlib import Path

from retcom_market.news.models import Category, HighEvent, Impact, NewsItem, Tags

C = Category

CATEGORY_RULES: dict[Category, tuple[str, ...]] = {
    C.MONETARY_POLICY: (
        r"\brepo rate\b",
        r"\bmonetary policy\b",
        r"\bmpc\b",
        r"\bfomc\b",
        r"\binterest rates?\b",
        r"\brate (cut|hike)s?\b",
        r"\b(hikes?|cuts?|holds?) (interest )?rates?\b",
        r"\bpolicy rate\b",
        r"\bfederal funds\b",
        r"\bcrr\b",
        r"\bslr\b",
        r"\bcentral bank\b",
        r"\bmonetary\b",
    ),
    C.INFLATION: (
        r"\binflation\b",
        r"\bcpi\b",
        r"\bconsumer price",
        r"\bwpi\b",
        r"\bwholesale price",
        r"\bproducer price",
        r"\bppi\b",
        r"\bpce\b",
        r"\bprice index\b",
    ),
    C.JOBS: (
        r"\bpayrolls?\b",
        r"\bunemployment\b",
        r"\bjobless\b",
        r"\bjob openings\b",
        r"\bemployment situation\b",
        r"\bjobs report\b",
        r"\blabou?r market\b",
        r"\bjolts\b",
    ),
    C.GROWTH: (
        r"\bgdp\b",
        r"\bgross domestic product\b",
        r"\biip\b",
        r"\bindustrial (production|output)\b",
        r"\bpmi\b",
        r"\brecession\b",
        r"\beconomic growth\b",
        r"\bpersonal income\b",
        r"\btrade deficit\b",
        r"\bcurrent account\b",
    ),
    C.FISCAL_BUDGET: (
        r"\bunion budget\b",
        r"\bbudget\b",
        r"\bfiscal deficit\b",
        r"\bgst (collections?|council|rates?)\b",
        r"\btax (cuts?|hikes?|rates?)\b",
        r"\bgovernment borrowing\b",
    ),
    C.GEOPOLITICS: (
        r"(?<!price )(?<!trade )(?<!bidding )\bwar\b",
        r"\bmissiles?\b",
        r"\bsanctions?\b",
        r"\binvasion\b",
        r"\bceasefire\b",
        r"\bmilitary\b",
        r"\bhouthis?\b",
        r"\bterror",
        r"\bgeopolitic",
        r"\bairstrikes?\b",
    ),
    C.ELECTIONS: (
        r"\belections?\b",
        r"\bexit polls?\b",
        r"\bvote count",
        r"\blok sabha\b",
        r"\bassembly polls\b",
    ),
    C.GOVERNMENT_POLICY: (
        r"\btariffs?\b",
        r"\bpli\b",
        r"\bproduction[- ]linked incentive",
        r"\bcabinet (approves|nod)\b",
        r"\bexport ban\b",
        r"\b(import|customs|export) dut(y|ies)\b",
        r"\bexecutive order\b",
        r"\bministry of\b",
        r"\bgovernment (approves|announces|notifies)\b",
    ),
    C.REGULATION: (
        r"\bsebi\b",
        r"\bcirculars?\b",
        r"\bregulat",
        r"\bguidelines?\b",
        r"\bframework\b",
        r"\bpenalt(y|ies)\b",
        r"\bdirections?\b",
        r"\bcompliance\b",
        r"\bmaster direction",
        r"\badjudication\b",
        r"\bsettlement order\b",
        r"\bconsultation paper\b",
    ),
    C.EARNINGS: (
        r"\bq[1-4]\b.*\b(results?|earnings|profit|revenue|loss)\b",
        r"\bquarterly (results?|earnings)\b",
        r"\bnet profit\b",
        r"\bearnings\b",
        r"\bprofit (jumps|rises|falls|declines|surges)\b",
        r"\brevenue (rises|falls|grows|jumps|declines)\b",
        r"\bguidance\b",
    ),
    C.CORPORATE_ACTION: (
        r"\bdividend\b",
        r"\bbonus (issue|shares?)\b",
        r"\bstock split\b",
        r"\bbuy-?back\b",
        r"\brights issue\b",
        r"\brecord date\b",
        r"\bipo\b",
        r"\bqip\b",
        r"\bdemerger\b",
    ),
    C.MANAGEMENT_CHANGE: (
        r"\b(ceo|cfo|coo|md|chairman|chairperson|managing director|director)\b"
        r".*\b(resigns?|appointed|steps down|quits|named|elevated)\b",
        r"\b(resigns?|steps down|appoints?)\b.*\b(ceo|cfo|md|chairman|managing director)\b",
        r"\bauditor\b.*\bresign",
    ),
    C.M_AND_A: (
        r"\bacquisitions?\b",
        r"\bacquires?\b",
        r"\bmergers?\b",
        r"\bstake (sale|buy|purchase)\b",
        r"\btakeover\b",
        r"\bopen offer\b",
        r"\bto buy .* stake\b",
        r"\bamalgamation\b",
    ),
    C.CREDIT_RATING: (
        r"\b(rating|outlook)s?\b.*\b(upgrade|downgrade)[sd]?\b",
        r"\b(upgrade|downgrade)[sd]?\b.*\b(rating|outlook)\b",
        r"\bcredit rating\b",
        r"\b(moody'?s|fitch|crisil|icra|care ratings|s&p global ratings)\b",
    ),
    C.ORDER_WIN: (
        r"\b(bags?|bagged|clinch(es|ed)?)\b.*\b(order|contract|deal)s?\b",
        r"\bwins?\b.*\b(order|contract|deal)s?\b",
        r"\border (win|worth|inflow)",
        r"\bcontract worth\b",
        r"\bsecures?\b.*\b(order|contract)s?\b",
        r"\bletter of (award|intent)\b",
    ),
    C.COMMODITIES: (
        r"\bcrude\b",
        r"\boil prices?\b",
        r"\bbrent\b",
        r"\bopec\+?\b",
        r"\bgold\b",
        r"\bsilver\b",
        r"\bnatural gas\b",
        r"\bcopper\b",
        r"\bcommodit",
        r"\blng\b",
        r"\bpetroleum\b",
    ),
    C.FX_RATES: (
        r"\brupee\b",
        r"\bdollar index\b",
        r"\bdxy\b",
        r"\bforex\b",
        r"\bexchange rate\b",
        r"\byen\b",
        r"\b(treasury|bond|g-sec) yields?\b",
        r"\b10-year\b",
        r"\bforeign exchange reserves\b",
    ),
}

_COMPILED: tuple[tuple[Category, re.Pattern[str]], ...] = tuple(
    (cat, re.compile(p, re.IGNORECASE)) for cat, pats in CATEGORY_RULES.items() for p in pats
)

MACRO = frozenset({C.MONETARY_POLICY, C.INFLATION, C.JOBS, C.GROWTH, C.FISCAL_BUDGET})
COMPANY_EVENTS = frozenset(
    {C.EARNINGS, C.M_AND_A, C.CREDIT_RATING, C.MANAGEMENT_CHANGE, C.ORDER_WIN, C.CORPORATE_ACTION}
)
HIGH_KEYWORDS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (name, re.compile(p, re.IGNORECASE))
    for name, p in (
        ("repo_rate", r"\brepo rate\b"),
        ("fomc", r"\bfomc\b"),
        (
            "rate_decision",
            r"\b(rate (cut|hike)s?|(hikes?|cuts?) (interest |policy |repo )?rates?)\b",
        ),
        ("fed_funds", r"\bfederal funds rate\b"),
        ("war", r"(?<!price )(?<!trade )(?<!bidding )\bwar\b|\binvasion\b"),
        ("sanctions", r"\bsanctions\b"),
        ("union_budget", r"\bunion budget\b"),
        ("sovereign_rating", r"\bsovereign (credit )?rating\b"),
        ("market_halt", r"\b(trading halt|market[- ]wide circuit|circuit breaker)\b"),
    )
)
# Tier-1 headlines that are the market-moving release itself (title only).
TIER1_HIGH: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (name, re.compile(p, re.IGNORECASE))
    for name, p in (
        ("fomc_statement", r"\bfomc statement\b"),
        ("fomc_minutes", r"\bminutes of the federal open market committee\b"),
        ("policy_decision", r"\bmonetary policy (statement|decisions?)\b|\b(policy|repo) rate\b"),
        ("cpi_release", r"\bconsumer price index\b|\bcpi for all items\b"),
        ("jobs_release", r"\bemployment situation\b|\bpayroll employment\b|\bnonfarm payrolls?\b"),
        (
            "gdp_release",
            r"^(gdp|gross domestic product)\b[^,]*,?\s*\(?(advance|second|third) estimate",
        ),
        ("pce_release", r"\bpersonal income and outlays\b"),
        ("ppi_release", r"\bppi for final demand\b|\bproducer price index\b"),
        ("union_budget", r"\bunion budget\b"),
    )
)
OIL = re.compile(r"\b(crude|oil prices?|brent|opec\+?)\b", re.IGNORECASE)
CALENDAR_WINDOW = timedelta(hours=3)

# Sector keys used everywhere (symbols.csv must use the same keys).
SECTOR_KEYWORDS: dict[str, tuple[str, ...]] = {
    "banks": (r"\bbanks?\b", r"\bbanking\b", r"\blenders?\b", r"\bdeposits?\b", r"\bnim\b"),
    "nbfc": (r"\bnbfcs?\b", r"\bnon-banking\b", r"\bmicrofinance\b", r"\bhousing finance\b"),
    "it": (
        r"\bit (services|stocks|companies|sector)\b",
        r"\bsoftware services\b",
        r"\boutsourcing\b",
    ),
    "auto": (
        r"\bauto(mobile)?s?\b",
        r"\bcarmakers?\b",
        r"\btwo-wheelers?\b",
        r"\bpassenger vehicles?\b",
        r"\bev\b",
    ),
    "pharma": (r"\bpharma", r"\bdrugmakers?\b", r"\busfda\b", r"\bgenerics?\b"),
    "healthcare": (r"\bhospitals?\b", r"\bhealthcare\b"),
    "fmcg": (r"\bfmcg\b", r"\bconsumer goods\b", r"\bpackaged foods?\b"),
    "consumer": (r"\bretail(ers)?\b", r"\bjewell?ery\b", r"\bquick commerce\b"),
    "metals_mining": (
        r"\bsteel\b",
        r"\balumini?um\b",
        r"\bcopper\b",
        r"\bmetals?\b",
        r"\bmining\b",
        r"\bcoal\b",
    ),
    "oil_gas": (
        r"\bcrude\b",
        r"\boil marketing\b",
        r"\bomcs?\b",
        r"\brefin(ery|eries|ing)\b",
        r"\bnatural gas\b",
        r"\bopec\b",
    ),
    "power": (
        r"\bpower (sector|demand|tariffs?|generation)\b",
        r"\belectricity\b",
        r"\brenewables?\b",
        r"\bsolar\b",
    ),
    "realty": (r"\breal estate\b", r"\brealty\b", r"\bhousing (sales|demand|prices)\b"),
    "telecom": (r"\btelecom\b", r"\bspectrum\b", r"\btelcos?\b"),
    "capital_goods": (r"\bcapital goods\b", r"\border book\b", r"\bepc\b", r"\bcapex\b"),
    "infrastructure": (r"\binfrastructure\b", r"\bports?\b", r"\bhighways?\b"),
    "defence": (r"\bdefen[cs]e\b",),
    "cement": (r"\bcement\b",),
    "insurance": (r"\binsurers?\b", r"\binsurance\b", r"\birdai\b"),
    "aviation": (r"\bairlines?\b", r"\baviation\b", r"\bjet fuel\b", r"\batf\b"),
    "chemicals": (r"\bchemicals?\b", r"\bpaints?\b", r"\bfertili[sz]ers?\b"),
    "capital_markets": (
        r"\bbrokers?\b",
        r"\bdepositor(y|ies)\b",
        r"\bstock exchanges?\b",
        r"\bamcs?\b",
        r"\bmutual funds?\b",
        r"\bf&o\b",
    ),
}
_SECTOR_COMPILED: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (sector, re.compile(p, re.IGNORECASE)) for sector, pats in SECTOR_KEYWORDS.items() for p in pats
)
# First-order movers per macro category (impact playbook §1).
CATEGORY_SECTORS: dict[Category, tuple[str, ...]] = {
    C.MONETARY_POLICY: ("banks", "nbfc", "realty", "auto"),
    C.INFLATION: ("banks", "nbfc", "realty", "fmcg"),
    C.FX_RATES: ("it", "pharma", "oil_gas"),
}


@dataclass(frozen=True, slots=True)
class SymbolEntry:
    symbol: str
    exchange: str
    name: str
    sector: str
    pattern: re.Pattern[str]

    @property
    def qualified(self) -> str:
        return f"{self.exchange}:{self.symbol}"


class SymbolIndex:
    def __init__(self, entries: Sequence[SymbolEntry]) -> None:
        self._entries = tuple(entries)

    def __len__(self) -> int:
        return len(self._entries)

    def match(self, text: str) -> list[SymbolEntry]:
        return [e for e in self._entries if e.pattern.search(text)]

    @classmethod
    def from_csv_text(cls, text: str) -> SymbolIndex:
        lines = [ln for ln in text.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
        reader = csv.DictReader(io.StringIO("\n".join(lines)))
        if reader.fieldnames is None or set(reader.fieldnames) != {
            "symbol",
            "exchange",
            "name",
            "aliases",
            "sector",
        }:
            raise ValueError("symbols csv needs columns: symbol,exchange,name,aliases,sector")
        entries: list[SymbolEntry] = []
        for row in reader:
            symbol, exchange = row["symbol"].strip(), row["exchange"].strip()
            if not re.fullmatch(r"[A-Z0-9&\-]{1,20}", symbol) or exchange not in {"NSE", "BSE"}:
                raise ValueError(f"bad symbol row: {symbol!r}")
            sector = row["sector"].strip()
            if sector not in SECTOR_KEYWORDS:
                raise ValueError(f"unknown sector {sector!r} for {symbol}")
            aliases = [a.strip() for a in row["aliases"].split("|") if len(a.strip()) >= 2]
            if not aliases:
                raise ValueError(f"no aliases for {symbol}")
            alt = "|".join(re.escape(a) for a in sorted(aliases, key=len, reverse=True))
            pattern = re.compile(rf"(?<![A-Za-z0-9])(?:{alt})(?![A-Za-z0-9])")
            entries.append(SymbolEntry(symbol, exchange, row["name"].strip(), sector, pattern))
        return cls(entries)

    @classmethod
    def load(cls, path: Path | None = None) -> SymbolIndex:
        if path is not None:
            return cls.from_csv_text(path.read_text(encoding="utf-8"))
        text = (
            resources.files("retcom_market.news")
            .joinpath("defaults", "symbols.csv")
            .read_text("utf-8")
        )
        return cls.from_csv_text(text)


def categorize(text: str, defaults: Iterable[Category] = ()) -> tuple[Category, ...]:
    found: list[Category] = list(dict.fromkeys(defaults))
    for cat, pattern in _COMPILED:
        if cat not in found and pattern.search(text):
            found.append(cat)
    return tuple(found) if found else (C.MARKETS_GENERAL,)


def sectors_for(
    text: str, categories: Sequence[Category], symbols: Sequence[SymbolEntry]
) -> tuple[str, ...]:
    found: list[str] = [s.sector for s in symbols]
    for sector, pattern in _SECTOR_COMPILED:
        if pattern.search(text):
            found.append(sector)
    for cat in categories:
        found.extend(CATEGORY_SECTORS.get(cat, ()))
    return tuple(sorted(set(found)))


def score_impact(
    item: NewsItem,
    text: str,
    categories: Sequence[Category],
    symbols: Sequence[SymbolEntry],
    high_events: Sequence[HighEvent],
) -> tuple[Impact, str]:
    cats = set(categories)
    title = item.title
    if item.tier == 1:
        for name, pattern in TIER1_HIGH:
            if pattern.search(title):
                return Impact.HIGH, f"tier1_release:{name}"
    for name, pattern in HIGH_KEYWORDS:
        if pattern.search(title):
            return Impact.HIGH, f"keyword:{name}"
    for ev in high_events:
        if ev.category in cats and abs(ev.scheduled_at - item.published_at) <= CALENDAR_WINDOW:
            return Impact.HIGH, f"calendar:{ev.event_key}"
    macro = sorted(cats & MACRO)
    if item.tier == 1 and macro:
        return Impact.MEDIUM, f"tier1_macro:{macro[0]}"
    if item.tier == 1 and C.REGULATION in cats:
        return Impact.MEDIUM, "tier1_regulation"
    for name, pattern in HIGH_KEYWORDS:
        if pattern.search(text):
            return Impact.MEDIUM, f"keyword_in_summary:{name}"
    company = sorted(cats & COMPANY_EVENTS)
    if symbols and company:
        return Impact.MEDIUM, f"large_cap_event:{company[0]}"
    if C.COMMODITIES in cats and OIL.search(text):
        return Impact.MEDIUM, "oil"
    if cats & {C.GEOPOLITICS, C.ELECTIONS, C.GOVERNMENT_POLICY, C.CREDIT_RATING}:
        return Impact.MEDIUM, "policy_or_geopolitics"
    if macro:
        return Impact.MEDIUM, f"macro_media:{macro[0]}"
    return Impact.LOW, "default"


def tag(
    item: NewsItem,
    *,
    symbols: SymbolIndex,
    high_events: Sequence[HighEvent] = (),
    default_categories: Iterable[Category] = (),
) -> Tags:
    text = " ".join((item.title, item.summary, " ".join(item.raw_categories)))
    categories = categorize(text, default_categories)
    matched = symbols.match(f"{item.title} {item.summary}")
    impact, reason = score_impact(item, text, categories, matched, high_events)
    return Tags(
        categories=categories,
        impact=impact,
        impact_reason=reason,
        sectors=sectors_for(text, categories, matched),
        symbols=tuple(sorted({m.qualified for m in matched})),
    )

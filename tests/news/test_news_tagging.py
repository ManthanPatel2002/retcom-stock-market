from datetime import timedelta

import pytest
from conftest import NOW

from retcom_market.news.models import Category, HighEvent, Impact, NewsItem, Region
from retcom_market.news.normalize import url_hash
from retcom_market.news.tagging import SymbolIndex, categorize, tag

C = Category


def news(title: str, summary: str = "", tier: int = 3, minutes: int = 0) -> NewsItem:
    url = f"https://a.example.com/{abs(hash(title))}"
    return NewsItem(
        source_key="s",
        external_id=url,
        url=url,
        url_hash=url_hash(url),
        title=title,
        summary=summary,
        published_at=NOW + timedelta(minutes=minutes),
        published_estimated=False,
        fetched_at=NOW,
        region=Region.IN,
        tier=tier,
    )


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("RBI MPC hikes repo rate by 50 bps", C.MONETARY_POLICY),
        ("India CPI inflation eases to 5.2% in November", C.INFLATION),
        ("US nonfarm payrolls rise 150,000; unemployment at 4.3%", C.JOBS),
        ("India Q2 GDP grows 7.9%", C.GROWTH),
        ("Union Budget 2027: fiscal deficit target", C.FISCAL_BUDGET),
        ("Missile strikes hit tankers in Red Sea as Houthis escalate", C.GEOPOLITICS),
        ("Exit polls point to a clear majority", C.ELECTIONS),
        ("US announces new tariffs on steel imports", C.GOVERNMENT_POLICY),
        ("SEBI issues circular on F&O position limits", C.REGULATION),
        ("TCS Q3 results: net profit rises 9%", C.EARNINGS),
        ("Board approves 1:1 bonus issue and record date", C.CORPORATE_ACTION),
        ("Infosys CFO resigns; company names interim CFO", C.MANAGEMENT_CHANGE),
        ("Company acquires 60% stake in rival", C.M_AND_A),
        ("Moody's upgrades India's sovereign rating outlook", C.CREDIT_RATING),
        ("L&T wins large order from Middle East client", C.ORDER_WIN),
        ("Brent crude rises as OPEC+ cuts output", C.COMMODITIES),
        ("Rupee hits record low against the dollar", C.FX_RATES),
    ],
)
def test_category_rules(text, expected):
    assert expected in categorize(text)


def test_no_match_is_markets_general():
    assert categorize("Sensex, Nifty end flat") == (C.MARKETS_GENERAL,)


def test_price_war_is_not_geopolitics():
    assert C.GEOPOLITICS not in categorize("Telecom price war heats up")


def test_default_categories_come_first():
    assert categorize("Sample", [C.REGULATION]) == (C.REGULATION,)


def test_tier1_release_headline_is_high(symbols):
    tags = tag(news("Federal Reserve issues FOMC statement", tier=1), symbols=symbols)
    assert tags.impact is Impact.HIGH and tags.impact_reason == "tier1_release:fomc_statement"


def test_tier1_macro_without_release_headline_is_medium(symbols):
    tags = tag(news("GDP by County and Personal Income by County, 2025", tier=1), symbols=symbols)
    assert (tags.impact, tags.impact_reason) == (Impact.MEDIUM, "tier1_macro:growth")


def test_media_headline_keyword_is_high(symbols):
    tags = tag(news("RBI's surprise 50 bps rate hike drags bonds lower"), symbols=symbols)
    assert (tags.impact, tags.impact_reason) == (Impact.HIGH, "keyword:rate_decision")


def test_keyword_only_in_summary_is_medium(symbols):
    tags = tag(
        news("Gold recovers from day's low", "Traders eye the Fed rate cut next week"),
        symbols=symbols,
    )
    assert tags.impact is Impact.MEDIUM and tags.impact_reason.startswith("keyword_in_summary")


def test_calendar_window_makes_matching_item_high(symbols):
    events = [HighEvent("US_CPI", C.INFLATION, NOW + timedelta(hours=1))]
    item = news("US inflation cools in November, data show")
    assert tag(item, symbols=symbols, high_events=events).impact_reason == "calendar:US_CPI"
    far = news("US inflation cools in November, data show", minutes=60 * 5)
    assert tag(far, symbols=symbols, high_events=events).impact is not Impact.HIGH


def test_tier1_regulation_is_medium(symbols):
    tags = tag(
        news("Circular on intraday position limits", tier=1),
        symbols=symbols,
        default_categories=[C.REGULATION],
    )
    assert (tags.impact, tags.impact_reason) == (Impact.MEDIUM, "tier1_regulation")


def test_large_cap_company_event_is_medium_with_symbol_and_sector(symbols):
    tags = tag(news("Infosys bags $500 million deal from European bank"), symbols=symbols)
    assert tags.impact is Impact.MEDIUM and tags.impact_reason == "large_cap_event:order_win"
    assert tags.symbols == ("NSE:INFY",)
    assert "it" in tags.sectors


def test_oil_news_is_medium_and_maps_sector(symbols):
    tags = tag(news("Crude oil prices jump as OPEC+ extends cuts"), symbols=symbols)
    assert (tags.impact, tags.impact_reason) == (Impact.MEDIUM, "oil")
    assert "oil_gas" in tags.sectors


def test_plain_market_wrap_is_low(symbols):
    tags = tag(news("Sensex, Nifty end flat ahead of US data"), symbols=symbols)
    assert (tags.impact, tags.symbols) == (Impact.LOW, ())


def test_rate_news_maps_rate_sensitive_sectors(symbols):
    tags = tag(news("RBI hikes repo rate by 50 bps"), symbols=symbols)
    assert {"banks", "nbfc", "realty", "auto"} <= set(tags.sectors)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("L&T shares rise", ("NSE:LT",)),
        ("Larsen & Toubro bags order", ("NSE:LT",)),
        ("SBI and HDFC Bank lead gains", ("NSE:HDFCBANK", "NSE:SBIN")),
        ("Dr Reddy’s gets USFDA nod", ("NSE:DRREDDY",)),
        ("M&M sales rise", ("NSE:M&M",)),
    ],
)
def test_symbol_matching(symbols, text, expected):
    assert tuple(sorted(m.qualified for m in symbols.match(text))) == expected


@pytest.mark.parametrize(
    "text",
    [
        "Itc is not ITCH",  # case-sensitive, word boundary
        "the titanic sank",  # 'Titan' must be a whole word
        "an eternal question",  # bare 'Eternal' is not an alias
        "SBIN shares",  # ticker alone is not an alias for SBI
        "Reliance Power rises",  # 'Reliance' alone is ambiguous: not mapped
    ],
)
def test_symbol_matching_avoids_false_positives(symbols, text):
    assert symbols.match(text) == []


def test_symbol_csv_validation():
    header = "symbol,exchange,name,aliases,sector\n"
    with pytest.raises(ValueError):
        SymbolIndex.from_csv_text(header + "bad sym,NSE,X,X Ltd,it\n")
    with pytest.raises(ValueError):
        SymbolIndex.from_csv_text(header + "ABC,NSE,X,X Ltd,unknown_sector\n")
    with pytest.raises(ValueError):
        SymbolIndex.from_csv_text("a,b\n1,2\n")
    idx = SymbolIndex.from_csv_text("# comment\n" + header + "ABC,BSE,Abc Ltd,Abc Ltd,it\n")
    assert [m.qualified for m in idx.match("Abc Ltd posts record")] == ["BSE:ABC"]


def test_packaged_seed_loads(symbols):
    assert len(symbols) >= 45

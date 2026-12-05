from pathlib import Path

import pytest

from retcom_market.news.cli import build_parser
from retcom_market.news.config import load_config
from retcom_market.news.query import last_india_close, normalize_symbol


def test_packaged_config_is_valid_and_https_only():
    cfg = load_config()
    assert cfg.enabled_sources
    assert all(s.url.startswith("https://") for s in cfg.sources)
    disabled = {s.key for s in cfg.sources if not s.enabled}
    assert len(disabled) == 23 and all(k.startswith("nse_") for k in disabled)
    assert min(s.interval_s for s in cfg.enabled_sources) == 120


def test_config_rejects_unknown_fields_and_http(tmp_path: Path):
    base = (
        '[calendar]\nbls_ics_url="https://a.example.com/x.ics"\nbls_api_url="https://a.example.com/api"\n'
        '[[sources]]\nkey="a_b"\nname="A B"\nkind="rss"\nregion="IN"\ntier=1\ninterval_s=120\n'
    )
    good = tmp_path / "good.toml"
    good.write_text(base + 'url="https://a.example.com/rss"\n')
    assert load_config(good).sources[0].key == "a_b"
    for extra in (
        'url="http://a.example.com/rss"\n',
        'url="https://a.example.com/rss"\nscrape=true\n',
    ):
        bad = tmp_path / "bad.toml"
        bad.write_text(base + extra)
        with pytest.raises(ValueError):
            load_config(bad)


def test_config_rejects_too_fast_polling(tmp_path: Path):
    bad = tmp_path / "fast.toml"
    bad.write_text(
        '[calendar]\nbls_ics_url="https://a.example.com/x.ics"\nbls_api_url="https://a.example.com/api"\n'
        '[[sources]]\nkey="a_b"\nname="A B"\nkind="rss"\nregion="IN"\ntier=1\ninterval_s=10\n'
        'url="https://a.example.com/rss"\n'
    )
    with pytest.raises(ValueError):
        load_config(bad)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("infy", "NSE:INFY"), ("BSE:500325", "BSE:500325"), ("NSE:M&M", "NSE:M&M")],
)
def test_normalize_symbol(raw, expected):
    assert normalize_symbol(raw) == expected


@pytest.mark.parametrize("raw", ["", "NYSE:IBM", "INFY; DROP TABLE", "A" * 30])
def test_normalize_symbol_rejects(raw):
    with pytest.raises(ValueError):
        normalize_symbol(raw)


def test_last_india_close_skips_weekend():
    from datetime import UTC, datetime

    monday_8am_ist = datetime(2026, 12, 7, 2, 30, tzinfo=UTC)
    assert last_india_close(monday_8am_ist) == datetime(
        2026, 12, 4, 10, 0, tzinfo=UTC
    )  # Fri 15:30 IST


@pytest.mark.parametrize(
    "argv",
    [
        ["latest", "--limit", "0"],
        ["latest", "--sector", "crypto"],
        ["latest", "--impact", "extreme"],
        ["events", "--days", "999"],
        ["calendar", "set", "--key", "IN_CPI", "--date", "2026-12-14", "--actual", "abc"],
        ["calendar", "set", "--key", "IN CPI;", "--date", "2026-12-14"],
        ["calendar", "set", "--key", "IN_CPI", "--date", "14/12/2026"],
        ["digest", "--since", "yesterday"],
    ],
)
def test_cli_rejects_bad_input(argv):
    with pytest.raises(SystemExit):
        build_parser().parse_args(argv)


def test_cli_parses_good_input():
    args = build_parser().parse_args(
        ["calendar", "set", "--key", "in_cpi", "--date", "2026-12-14", "--actual", "5.90"]
    )
    assert args.key == "IN_CPI" and str(args.actual) == "5.90"
    args = build_parser().parse_args(["digest", "--since", "2026-12-04T15:30"])
    assert args.since.utcoffset().total_seconds() == 5.5 * 3600

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from retcom_market.advisor.data.manual_import import ImportError_, import_file

FX = Path(__file__).parent / "fixtures"


def test_fii_dii_parses_indian_numbers_and_rejects_bad_rows():
    r = import_file(FX / "fii_dii.csv", "fii_dii")
    assert len(r.rows) == 2 and r.rejected == ["line 4: unrecognised date: 'bad-date'"]
    fii = r.rows[0].model_dump()
    assert fii["category"] == "FII/FPI" and fii["net_cr"] == Decimal("-654.33")
    assert r.rows[1].model_dump()["buy_cr"] == Decimal("11000.00")


def test_participant_oi_skips_title_line_and_needs_date():
    r = import_file(FX / "poi.csv", "participant_oi", day=date(2026, 12, 5))
    assert [x.model_dump()["client_type"] for x in r.rows] == ["Client", "FII"]
    assert "option_stock_call_long" in r.unknown_columns
    r2 = import_file(FX / "poi.csv", "participant_oi")
    assert r2.rows == [] and len(r2.rejected) == 2


def test_bulk_deals_lakh_commas_and_bad_side():
    r = import_file(FX / "bulk.csv", "bulk_block")
    assert len(r.rows) == 1 and r.rows[0].model_dump()["quantity"] == 500000
    assert r.rejected and r.rejected[0].startswith("line 3")
    assert r.unknown_columns == []


def test_rejects_wrong_type_and_missing_columns(tmp_path: Path):
    p = tmp_path / "x.txt"
    p.write_text("a")
    with pytest.raises(ImportError_):
        import_file(p, "fii_dii")
    q = tmp_path / "x.csv"
    q.write_text("Category,Date\nFII,05-Dec-2026\n")
    with pytest.raises(ImportError_, match="missing columns"):
        import_file(q, "fii_dii")

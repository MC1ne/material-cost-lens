import pytest

from app.config import Material
from app.data_source import parse_fred_csv, to_usd_per_kg

CSV = "observation_date,PALUMUSDM\n2004-12-01,1800\n2024-01-01,2200.5\n2024-02-01,.\n2024-03-01,2300\n"


def test_parse_skips_missing_and_old_values():
    assert parse_fred_csv(CSV) == [("2024-01", 2200.5), ("2024-03", 2300.0)]


def test_price_series_converted_to_kg():
    m = Material("aluminium", "Aluminium", "PALUMUSDM", "price")
    assert to_usd_per_kg(m, [("2024-01", 2000.0)]) == [("2024-01", 2.0)]


def test_index_series_anchored_to_reference_price():
    m = Material("steel", "Steel", "WPU101", "index", 1.0, "2024-01")
    result = to_usd_per_kg(m, [("2024-01", 200.0), ("2024-02", 220.0)])
    assert result == [("2024-01", 1.0), ("2024-02", pytest.approx(1.1))]

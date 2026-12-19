import pytest

from app.config import Material
from app.data_source import parse_observations, to_usd_per_kg

PAYLOAD = {"observations": [
    {"date": "2004-12-01", "value": "1800"},
    {"date": "2024-01-01", "value": "2200.5"},
    {"date": "2024-02-01", "value": "."},
    {"date": "2024-03-01", "value": "2300"},
]}


def test_parse_skips_missing_and_old_values():
    assert parse_observations(PAYLOAD) == [("2024-01", 2200.5), ("2024-03", 2300.0)]


def test_price_series_converted_to_kg():
    m = Material("aluminium", "Aluminium", "PALUMUSDM", "price")
    assert to_usd_per_kg(m, [("2024-01", 2000.0)]) == [("2024-01", 2.0)]


def test_index_series_anchored_to_reference_price():
    m = Material("steel", "Steel", "WPU101", "index", 1.0, "2024-01")
    result = to_usd_per_kg(m, [("2024-01", 200.0), ("2024-02", 220.0)])
    assert result == [("2024-01", 1.0), ("2024-02", pytest.approx(1.1))]

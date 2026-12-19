"""Download monthly material prices from the FRED public CSV endpoint (no API key needed)."""

import csv
import io

import httpx

from app.config import FRED_CSV_URL, HISTORY_START, MATERIALS, Material


def parse_fred_csv(text: str) -> list[tuple[str, float]]:
    """Turn FRED's CSV into a list of (month "YYYY-MM", value).

    FRED marks missing values with "." - those rows are skipped.
    """
    rows = list(csv.reader(io.StringIO(text)))
    if not rows:
        return []
    observations = []
    for date, value in rows[1:]:  # first row is the header
        if value in (".", "") or date < HISTORY_START:
            continue
        observations.append((date[:7], float(value)))
    return observations


def to_usd_per_kg(material: Material, observations: list[tuple[str, float]]) -> list[tuple[str, float]]:
    """Convert raw series values into USD per kg (see config.py for the formula)."""
    if material.kind == "price":
        return [(month, value / 1000) for month, value in observations]

    by_month = dict(observations)
    if material.reference_month not in by_month:
        raise ValueError(f"{material.series_id} has no value for reference month {material.reference_month}")
    reference_index = by_month[material.reference_month]
    return [
        (month, material.reference_price_usd_per_kg * value / reference_index)
        for month, value in observations
    ]


def fetch_material(material: Material, client: httpx.Client) -> list[tuple[str, float]]:
    response = client.get(FRED_CSV_URL.format(series_id=material.series_id))
    response.raise_for_status()
    return to_usd_per_kg(material, parse_fred_csv(response.text))


def fetch_all() -> dict[str, list[tuple[str, float]]]:
    """Download every material. Returns {material_key: [(month, usd_per_kg), ...]}."""
    headers = {"User-Agent": "material-cost-lens/1.0 (portfolio project)"}
    with httpx.Client(timeout=30, follow_redirects=True, headers=headers) as client:
        return {key: fetch_material(material, client) for key, material in MATERIALS.items()}

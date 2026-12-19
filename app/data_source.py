"""Download monthly material prices from FRED (Federal Reserve Bank of St. Louis).

Uses the official FRED API (https://fred.stlouisfed.org/docs/api/fred/), which needs a
free API key in the FRED_API_KEY environment variable.
"""

import os

import httpx

from app.config import FRED_API_URL, HISTORY_START, MATERIALS, Material


class MissingApiKey(RuntimeError):
    pass


def parse_observations(payload: dict) -> list[tuple[str, float]]:
    """Turn the API's JSON into a list of (month "YYYY-MM", value).

    FRED marks missing values with "." - those rows are skipped.
    """
    observations = []
    for row in payload.get("observations", []):
        date, value = row["date"], row["value"]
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


def fetch_material(material: Material, client: httpx.Client, api_key: str) -> list[tuple[str, float]]:
    response = client.get(
        FRED_API_URL,
        params={
            "series_id": material.series_id,
            "api_key": api_key,
            "file_type": "json",
            "observation_start": HISTORY_START,
        },
    )
    response.raise_for_status()
    return to_usd_per_kg(material, parse_observations(response.json()))


def fetch_all() -> dict[str, list[tuple[str, float]]]:
    """Download every material. Returns {material_key: [(month, usd_per_kg), ...]}."""
    api_key = os.environ.get("FRED_API_KEY")
    if not api_key:
        raise MissingApiKey(
            "Set FRED_API_KEY first. Get a free key at https://fredaccount.stlouisfed.org/apikeys"
        )
    with httpx.Client(timeout=30) as client:
        return {key: fetch_material(material, client, api_key) for key, material in MATERIALS.items()}

"""Settings and the list of materials the tool tracks.

Every material comes from a public FRED series (Federal Reserve Bank of St. Louis).
FRED republishes two kinds of data that we use:

* "price" series: IMF global commodity prices in US dollars per metric ton.
  We convert them to USD per kg by dividing by 1000.
* "index" series: US Producer Price Indices (PPI). An index has no unit, so we
  anchor it to a reference price per kg on a reference month and scale it:

      price_per_kg(month) = reference_price * index(month) / index(reference_month)

  This is the same idea cost engineers use for material price escalation clauses.
"""

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Material:
    key: str
    name: str
    series_id: str
    kind: str  # "price" (USD per metric ton) or "index" (PPI)
    reference_price_usd_per_kg: float | None = None
    reference_month: str | None = None  # "YYYY-MM", only for index series


MATERIALS: dict[str, Material] = {
    m.key: m
    for m in [
        Material("aluminium", "Aluminium", "PALUMUSDM", "price"),
        Material("copper", "Copper", "PCOPPUSDM", "price"),
        Material("nickel", "Nickel", "PNICKUSDM", "price"),
        # Assumed anchor prices, roughly typical for automotive purchasing in early 2024.
        # They are clearly marked as assumptions in the README and can be changed here.
        Material("steel", "Steel (hot-rolled)", "WPU101", "index", 0.85, "2024-01"),
        Material("plastic", "Plastic resin (PP/PE)", "WPU066", "index", 1.40, "2024-01"),
    ]
}

FRED_CSV_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.environ.get("COST_LENS_DB", BASE_DIR / "data" / "cost_lens.db"))
PARTS_PATH = BASE_DIR / "data" / "parts.json"

# Only use data from this year on: older history is less relevant and makes the model slower.
HISTORY_START = "2005-01-01"
FORECAST_MONTHS = 6

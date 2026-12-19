"""Download all material prices and store them in SQLite.

Run it on its own with:  python -m app.ingest
"""

from contextlib import closing

from app import data_source, database


def ingest() -> dict[str, int]:
    data = data_source.fetch_all()
    with closing(database.connect()) as conn:
        return {material: database.save_prices(conn, material, rows) for material, rows in data.items()}


if __name__ == "__main__":
    for material, count in ingest().items():
        print(f"{material:10s} {count:4d} months saved")

"""SQLite storage for material prices.

One table, one row per material per month. The primary key makes re-running the
download safe: an existing month is updated instead of duplicated.
"""

import sqlite3
from contextlib import closing
from pathlib import Path

from app.config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS material_prices (
    material     TEXT NOT NULL,
    month        TEXT NOT NULL,          -- 'YYYY-MM'
    usd_per_kg   REAL NOT NULL,
    PRIMARY KEY (material, month)
);
"""


def connect(path: Path | None = None) -> sqlite3.Connection:
    path = path or DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute(SCHEMA)
    return conn


def save_prices(conn: sqlite3.Connection, material: str, rows: list[tuple[str, float]]) -> int:
    with conn:
        conn.executemany(
            "INSERT INTO material_prices (material, month, usd_per_kg) VALUES (?, ?, ?) "
            "ON CONFLICT(material, month) DO UPDATE SET usd_per_kg = excluded.usd_per_kg",
            [(material, month, price) for month, price in rows],
        )
    return len(rows)


def get_history(conn: sqlite3.Connection, material: str) -> list[tuple[str, float]]:
    return conn.execute(
        "SELECT month, usd_per_kg FROM material_prices WHERE material = ? ORDER BY month",
        (material,),
    ).fetchall()


def latest_prices(conn: sqlite3.Connection) -> dict[str, tuple[str, float]]:
    """Most recent price per material: {material: (month, usd_per_kg)}."""
    rows = conn.execute(
        """
        SELECT p.material, p.month, p.usd_per_kg
        FROM material_prices p
        JOIN (SELECT material, MAX(month) AS month FROM material_prices GROUP BY material) last
          ON p.material = last.material AND p.month = last.month
        """
    ).fetchall()
    return {material: (month, price) for material, month, price in rows}


def has_data(path: Path | None = None) -> bool:
    path = path or DB_PATH
    if not path.exists():
        return False
    with closing(connect(path)) as conn:
        return conn.execute("SELECT COUNT(*) FROM material_prices").fetchone()[0] > 0

"""API test with generated prices, so it runs without internet."""

import json

import numpy as np
import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    from app import config, database

    db_path = tmp_path / "test.db"
    monkeypatch.setattr(database, "DB_PATH", db_path)
    conn = database.connect(db_path)
    months = [f"{2015 + i // 12}-{i % 12 + 1:02d}" for i in range(120)]
    rng = np.random.default_rng(1)
    for key in config.MATERIALS:
        prices = 2 * np.exp(np.cumsum(rng.normal(0, 0.02, len(months))))
        database.save_prices(conn, key, list(zip(months, prices.tolist())))
    conn.close()

    from app import main
    main._analysis.cache_clear()
    with TestClient(main.app) as test_client:
        yield test_client


def test_materials(client):
    data = client.get("/api/materials").json()
    assert {m["material"] for m in data} == {"aluminium", "copper", "nickel", "steel", "plastic"}


def test_material_detail_has_forecast(client):
    data = client.get("/api/materials/copper").json()
    assert len(data["forecast"]) == 6
    assert data["forecast"][0]["month"] == "2025-01"


def test_cost_for_example_part(client):
    part = client.get("/api/parts").json()[0]
    result = client.post("/api/cost", json=part).json()
    assert result["today"]["total"] > 0
    assert result["in_months"] == 6


def test_unknown_material_returns_422(client):
    part = {"name": "x", "materials": [{"material": "gold", "net_kg": 1}]}
    assert client.post("/api/cost", json=part).status_code == 422


def test_dashboard_renders(client):
    assert "Material Cost Lens" in client.get("/").text

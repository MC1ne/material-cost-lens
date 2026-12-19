"""FastAPI web app: HTML dashboard plus a small JSON REST API.

Endpoints
---------
GET  /                         dashboard (HTML)
GET  /api/materials            latest price per material
GET  /api/materials/{key}      price history + forecast + model evaluation
GET  /api/parts                example parts from data/parts.json
POST /api/cost                 should-cost breakdown for a part, today and in 6 months
POST /api/summary              optional AI briefing (needs ANTHROPIC_API_KEY)
POST /api/refresh              download fresh data from FRED
"""

import json
from contextlib import asynccontextmanager, closing
from functools import lru_cache

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app import ai_summary, database, forecast
from app.config import BASE_DIR, FORECAST_MONTHS, MATERIALS, PARTS_PATH
from app.cost_model import Part, calculate
from app.ingest import ingest


@asynccontextmanager
async def lifespan(_: FastAPI):
    if not database.has_data():
        ingest()
    yield


app = FastAPI(title="Material Cost Lens", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=BASE_DIR / "app" / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "app" / "templates")


@lru_cache(maxsize=32)
def _analysis(material: str, last_month: str) -> dict:
    """Forecast + evaluation for one material. Cached until new data arrives (last_month changes)."""
    with closing(database.connect()) as conn:
        history = database.get_history(conn, material)
    prices = [price for _, price in history]
    evaluation = forecast.evaluate(prices)
    return {
        "material": material,
        "name": MATERIALS[material].name,
        "history": [{"month": m, "usd_per_kg": round(p, 4)} for m, p in history],
        "forecast": [
            {"month": m, "usd_per_kg": round(p, 4)}
            for m, p in zip(forecast.next_months(last_month, FORECAST_MONTHS), forecast.forecast(prices, FORECAST_MONTHS))
        ],
        "evaluation": {
            "model_mape": evaluation.model_mape,
            "naive_mape": evaluation.naive_mape,
            "test_months": evaluation.test_months,
            "beats_naive": evaluation.beats_naive,
        },
    }


def _latest() -> dict[str, tuple[str, float]]:
    with closing(database.connect()) as conn:
        return database.latest_prices(conn)


def material_analysis(material: str) -> dict:
    latest = _latest()
    if material not in latest:
        raise HTTPException(404, f"Unknown material '{material}'")
    return _analysis(material, latest[material][0])


@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request):
    return templates.TemplateResponse(
        request, "index.html", {"materials": MATERIALS, "ai_enabled": ai_summary.is_enabled()}
    )


@app.get("/api/materials")
def list_materials():
    return [
        {"material": key, "name": MATERIALS[key].name, "month": month, "usd_per_kg": round(price, 4)}
        for key, (month, price) in sorted(_latest().items())
    ]


@app.get("/api/materials/{material}")
def get_material(material: str):
    return material_analysis(material)


@app.get("/api/parts")
def list_parts():
    return json.loads(PARTS_PATH.read_text())


@app.post("/api/cost")
def cost(part: Part):
    current_prices = {key: price for key, (_, price) in _latest().items()}
    forecast_prices = {
        item.material: material_analysis(item.material)["forecast"][-1]["usd_per_kg"]
        for item in part.materials
        if item.material in current_prices
    }
    try:
        today = calculate(part, current_prices)
        future = calculate(part, forecast_prices)
    except KeyError as error:
        raise HTTPException(422, str(error)) from error
    return {
        "today": today,
        "in_months": FORECAST_MONTHS,
        "forecast": future,
        "change_pct": round(100 * (future.total - today.total) / today.total, 2),
    }


@app.post("/api/summary")
def summary(part: Part):
    if not ai_summary.is_enabled():
        raise HTTPException(503, "Set ANTHROPIC_API_KEY to enable AI summaries")
    result = cost(part)
    return {"summary": ai_summary.summarize(result["today"].model_dump(), result["forecast"].model_dump())}


@app.post("/api/refresh")
def refresh():
    counts = ingest()
    _analysis.cache_clear()
    return {"rows_saved": counts}

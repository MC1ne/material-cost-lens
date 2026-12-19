# Material Cost Lens

![tests](../../actions/workflows/tests.yml/badge.svg)

A small cost engineering tool: it estimates what a car part **should cost** from live raw material
prices, and how that cost will likely move over the next 6 months.

It downloads real monthly prices for aluminium, copper, nickel, steel and plastic resin, stores them
in SQLite, forecasts them with a scikit-learn model, and shows a should-cost breakdown for a part
on a small web page. It runs with one Docker command.

![Dashboard with material prices and forecast](docs/dashboard.png)

![Should-cost breakdown for an aluminium control arm](docs/should-cost.png)

## Why

Buyers and cost engineers need to know whether a supplier's price is fair, and what happens to it when
material prices change. A *should-cost* model builds the price bottom-up from material, process,
overhead and profit, so you can see the cost drivers and argue about each of them.

## What it does

| Part | Technology | File |
|---|---|---|
| Downloads monthly material prices from a public API | `httpx`, FRED REST API | `app/data_source.py` |
| Stores them, one row per material and month | SQLite | `app/database.py` |
| Calculates a should-cost breakdown for a part | Python, Pydantic | `app/cost_model.py` |
| Forecasts prices 6 months ahead and checks the model against a baseline | scikit-learn (Ridge regression), NumPy | `app/forecast.py` |
| Serves a REST API and a dashboard | FastAPI, Jinja2 HTML, Chart.js | `app/main.py`, `app/templates/`, `app/static/` |
| Optional: writes a short negotiation briefing | Claude API (generative AI) | `app/ai_summary.py` |
| Runs anywhere | Docker, Docker Compose | `Dockerfile`, `docker-compose.yml` |
| Tests on every push | pytest, GitHub Actions | `tests/`, `.github/workflows/` |

## Quick start

The price data comes from the FRED API, which needs a free key. Create a FRED account and request a key at
https://fredaccount.stlouisfed.org/apikeys (it takes a minute), then put it in a `.env` file:

```bash
cp .env.example .env    # then paste your key after FRED_API_KEY=
```

With Docker:

```bash
docker compose up --build
```

Then open http://localhost:8000. The first start downloads the price history (a few seconds).

Without Docker (Python 3.11+):

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
export FRED_API_KEY=your_key_here
python -m app.ingest           # download prices into data/cost_lens.db
uvicorn app.main:app --reload  # start the web app
pytest                         # run the tests
```

To turn on the AI briefing, set an Anthropic API key before starting: `export ANTHROPIC_API_KEY=...`
(or put it in a `.env` file next to `docker-compose.yml`). Without a key the button is simply hidden.

## How it works

### 1. Data

All prices come from the [FRED API](https://fred.stlouisfed.org/docs/api/fred/) (Federal Reserve Bank
of St. Louis), a free REST API that returns each series as JSON.

| Material | FRED series | Source and unit |
|---|---|---|
| Aluminium | `PALUMUSDM` | IMF global price, USD per metric ton |
| Copper | `PCOPPUSDM` | IMF global price, USD per metric ton |
| Nickel | `PNICKUSDM` | IMF global price, USD per metric ton |
| Steel | `WPU101` | US Producer Price Index, iron and steel |
| Plastic resin | `WPU066` | US Producer Price Index, plastic resins and materials |

Steel and plastic have no free global price series, so I use a price index and anchor it to an assumed
price per kg in January 2024 (0.85 USD/kg for steel, 1.40 USD/kg for resin):

```
price_per_kg(month) = reference_price * index(month) / index(reference month)
```

This is the same idea as an index-based price adjustment clause in a supplier contract.

### 2. Should-cost model

```
material cost = Σ net weight × (1 + scrap rate) × price per kg
process cost  = machine hours × machine rate + labour hours × labour rate
overhead      = (material + process) × overhead rate
profit        = (material + process + overhead) × profit margin
should-cost   = material + process + overhead + profit
```

The example parts in `data/parts.json` (an aluminium control arm, a wiring harness section and a steel
door hinge) use made-up but plausible weights and rates. You can edit the JSON on the page and recalculate.

### 3. Forecast

The model predicts next month's price **change** (log return) from the changes of the previous
12 months, with Ridge regression. For 6 months it predicts one month at a time and feeds each
prediction back in.

Raw material prices are hard to predict, so the app does not just show a forecast. It also tests the
model on the last 24 months (always training only on data before the month it predicts) and compares
its error with the simplest guess, "next month = this month". Both errors are shown under the chart.

## API

| Method | Path | Returns |
|---|---|---|
| GET | `/api/materials` | Latest price per material |
| GET | `/api/materials/{material}` | History, 6-month forecast, model check |
| GET | `/api/parts` | Example parts |
| POST | `/api/cost` | Should-cost today and in 6 months for a part (JSON body) |
| POST | `/api/summary` | AI briefing for a part (needs `ANTHROPIC_API_KEY`) |
| POST | `/api/refresh` | Download fresh data |

Interactive docs: http://localhost:8000/docs

Example:

```bash
curl -X POST localhost:8000/api/cost -H "Content-Type: application/json" -d '{
  "name": "Bracket",
  "materials": [{"material": "steel", "net_kg": 1.2, "scrap_rate": 0.2}],
  "machine_hours": 0.03, "labour_hours": 0.02
}'
```

## Limitations

- Process rates, overheads, margins and the steel/plastic anchor prices are assumptions, not real supplier data.
- Prices are monthly averages in USD. Real purchasing uses contract prices, alloy surcharges and EUR.
- The forecast uses only past prices. Real price drivers (energy costs, demand, tariffs) are not in the model.

## Ideas for next steps

- Add energy prices and exchange rates as extra model features.
- Compare more models (gradient boosting, ARIMA) in the same backtest.
- Upload a bill of materials as CSV or Excel instead of editing JSON.

## License

MIT

// Front end: calls the JSON API and renders tiles, a chart and the cost table.
const usd = (v, digits = 2) => "$" + Number(v).toFixed(digits);
let chart;
let parts = [];

async function api(path, body) {
  const response = await fetch(path, body === undefined ? {} : {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail));
  return data;
}

function cell(tag, text, className) {
  const el = document.createElement(tag);
  el.textContent = text;
  if (className) el.className = className;
  return el;
}

async function loadTiles() {
  const box = document.getElementById("price-tiles");
  box.replaceChildren();
  for (const m of await api("/api/materials")) {
    const tile = cell("div", "", "tile");
    tile.append(cell("div", m.name, "label"), cell("div", usd(m.usd_per_kg) + "/kg", "value"), cell("div", m.month, "label"));
    box.append(tile);
  }
}

async function loadChart(material) {
  const data = await api(`/api/materials/${material}`);
  const history = data.history.slice(-60); // last 5 years
  const labels = [...history.map(p => p.month), ...data.forecast.map(p => p.month)];
  const actual = [...history.map(p => p.usd_per_kg), ...data.forecast.map(() => null)];
  const predicted = [...history.map(() => null), ...data.forecast.map(p => p.usd_per_kg)];
  predicted[history.length - 1] = history[history.length - 1].usd_per_kg; // connect the lines

  chart?.destroy();
  chart = new Chart(document.getElementById("price-chart"), {
    type: "line",
    data: {
      labels,
      datasets: [
        { label: "Actual (USD/kg)", data: actual, borderColor: "#1c69d4", pointRadius: 0, borderWidth: 2 },
        { label: "Forecast", data: predicted, borderColor: "#e8710a", borderDash: [6, 4], pointRadius: 0, borderWidth: 2 },
      ],
    },
    options: { interaction: { mode: "index", intersect: false }, scales: { x: { ticks: { maxTicksLimit: 10 } } } },
  });

  const e = data.evaluation;
  document.getElementById("model-quality").textContent =
    `Model check on the last ${e.test_months} months (one month ahead): ML error ${e.model_mape}% vs. ` +
    `${e.naive_mape}% for "no change". ` +
    (e.beats_naive ? "The model beats the naive guess here." : "The model does not beat the naive guess here, so treat the forecast with care.");
}

function renderCost(result) {
  const box = document.getElementById("cost-result");
  const table = document.createElement("table");
  const head = document.createElement("tr");
  ["", "Today", `In ${result.in_months} months`].forEach(h => head.append(cell("th", h)));
  table.append(head);

  const row = (label, a, b, className) => {
    const tr = document.createElement("tr");
    if (className) tr.className = className;
    tr.append(cell("td", label), cell("td", usd(a)), cell("td", usd(b)));
    table.append(tr);
  };
  result.today.material_lines.forEach((line, i) =>
    row(`${line.material} (${line.gross_kg.toFixed(2)} kg gross)`, line.cost, result.forecast.material_lines[i].cost));
  row("Process (machine + labour)", result.today.process_cost, result.forecast.process_cost);
  row("Overhead", result.today.overhead, result.forecast.overhead);
  row("Profit", result.today.profit, result.forecast.profit);
  row("Should-cost", result.today.total, result.forecast.total, "total");

  const change = cell("p", `Expected change: ${result.change_pct > 0 ? "+" : ""}${result.change_pct}%`,
    result.change_pct > 0 ? "up" : "down");
  box.replaceChildren(table, change);
}

function currentPart() {
  return JSON.parse(document.getElementById("part-json").value);
}

async function calculate() {
  const box = document.getElementById("cost-result");
  try {
    renderCost(await api("/api/cost", currentPart()));
  } catch (error) {
    box.replaceChildren(cell("p", error.message, "error"));
  }
}

async function aiSummary() {
  const out = document.getElementById("ai-result");
  out.textContent = "Writing briefing...";
  try {
    out.textContent = (await api("/api/summary", currentPart())).summary;
  } catch (error) {
    out.textContent = error.message;
  }
}

async function init() {
  const materialSelect = document.getElementById("material-select");
  materialSelect.addEventListener("change", () => loadChart(materialSelect.value));

  parts = await api("/api/parts");
  const partSelect = document.getElementById("part-select");
  parts.forEach((p, i) => partSelect.append(new Option(p.name, i)));
  const showPart = () => {
    document.getElementById("part-json").value = JSON.stringify(parts[partSelect.value], null, 2);
    calculate();
  };
  partSelect.addEventListener("change", showPart);
  document.getElementById("calc-btn").addEventListener("click", calculate);
  document.getElementById("ai-btn")?.addEventListener("click", aiSummary);

  await Promise.all([loadTiles(), loadChart(materialSelect.value)]);
  showPart();
}

init();

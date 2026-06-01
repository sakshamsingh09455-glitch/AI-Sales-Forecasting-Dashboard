const { useEffect, useMemo, useState } = React;

const money = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  maximumFractionDigits: 0,
});

const number = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });

function App() {
  const [data, setData] = useState(null);
  const [periods, setPeriods] = useState(12);
  const [model, setModel] = useState("Prophet");
  const [status, setStatus] = useState("Loading sample sales data...");
  const [error, setError] = useState("");

  const cards = useMemo(() => {
    if (!data) return [];
    return [
      ["Total revenue", money.format(data.kpis.revenue)],
      ["Forecast revenue", money.format(data.kpis.forecastRevenue)],
      ["Projected growth", `${data.kpis.growth}%`],
      ["Product segments", number.format(data.kpis.products)],
    ];
  }, [data]);

  async function loadDashboard(nextPeriods = periods, nextModel = model) {
    setError("");
    const response = await fetch(`/api/dashboard?periods=${nextPeriods}&model=${encodeURIComponent(nextModel)}`);
    const payload = await parseResponse(response);
    setData(payload);
    setStatus(`Forecast generated with ${payload.model}.`);
  }

  async function uploadCsv(event) {
    const file = event.target.files[0];
    if (!file) return;
    setStatus(`Uploading ${file.name}...`);
    setError("");
    const form = new FormData();
    form.append("file", file);
    form.append("periods", periods);
    form.append("model", model);
    try {
      const response = await fetch("/api/upload", { method: "POST", body: form });
      const payload = await parseResponse(response);
      setData(payload);
      setStatus(`${file.name} loaded successfully.`);
    } catch (err) {
      setError(err.message);
      setStatus("Upload failed.");
    } finally {
      event.target.value = "";
    }
  }

  function updatePeriods(event) {
    const next = Number(event.target.value);
    setPeriods(next);
    loadDashboard(next, model).catch((err) => setError(err.message));
  }

  function updateModel(event) {
    const next = event.target.value;
    setModel(next);
    loadDashboard(periods, next).catch((err) => setError(err.message));
  }

  useEffect(() => {
    loadDashboard().catch((err) => {
      setError(err.message);
      setStatus("Could not load dashboard.");
    });
  }, []);

  useEffect(() => {
    if (!data) return;
    drawForecast(data);
    drawProducts(data);
    drawSeasonality(data);
  }, [data]);

  return React.createElement(
    "div",
    { className: "app" },
    React.createElement(
      "header",
      { className: "topbar" },
      React.createElement(
        "div",
        { className: "brand" },
        React.createElement("h1", null, "AI Sales Forecasting Dashboard"),
        React.createElement("p", null, "Predict future sales trends and visualize business insights")
      ),
      React.createElement(
        "div",
        { className: "controls" },
        React.createElement(
          "select",
          { className: "control", value: model, onChange: updateModel, "aria-label": "Forecast model" },
          ["Prophet", "XGBoost", "LSTM"].map((item) => React.createElement("option", { key: item }, item))
        ),
        React.createElement(
          "select",
          { className: "control", value: periods, onChange: updatePeriods, "aria-label": "Forecast horizon" },
          [[8, "8 weeks"], [12, "12 weeks"], [26, "26 weeks"], [52, "52 weeks"]].map(([value, label]) =>
            React.createElement("option", { key: value, value }, label)
          )
        ),
        React.createElement(
          "label",
          { className: "upload-label" },
          "Upload CSV",
          React.createElement("input", { type: "file", accept: ".csv", onChange: uploadCsv })
        ),
        React.createElement("a", { className: "primary-button", href: "/api/export" }, "Export forecast")
      )
    ),
    React.createElement(
      "main",
      { className: "main" },
      React.createElement("div", { className: error ? "status error" : "status" }, error || status),
      React.createElement(
        "section",
        { className: "kpis" },
        cards.map(([label, value]) =>
          React.createElement("article", { className: "card", key: label },
            React.createElement("span", null, label),
            React.createElement("strong", null, value)
          )
        )
      ),
      React.createElement(
        "section",
        { className: "grid" },
        React.createElement(Panel, { title: "Revenue Forecast", meta: "Actuals, forecast, and confidence range" },
          React.createElement("div", { id: "forecastPlot", className: "plot" })
        ),
        React.createElement(Panel, { title: "Product-wise Insights", meta: "Top revenue contributors" },
          React.createElement("div", { id: "productPlot", className: "plot compact" })
        )
      ),
      React.createElement(
        "section",
        { className: "grid" },
        React.createElement(Panel, { title: "Seasonal Forecasting", meta: "Average sales by month" },
          React.createElement("div", { id: "seasonalityPlot", className: "plot compact" })
        ),
        React.createElement(Panel, { title: "Trend Analysis", meta: "Automated business observations" },
          React.createElement("ul", { className: "insights" },
            (data?.insights || []).map((item) => React.createElement("li", { key: item }, item))
          )
        )
      )
    )
  );
}

function Panel({ title, meta, children }) {
  return React.createElement(
    "article",
    { className: "panel" },
    React.createElement("div", { className: "panel-header" },
      React.createElement("h2", null, title),
      React.createElement("span", null, meta)
    ),
    children
  );
}

async function parseResponse(response) {
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.detail || "Request failed.");
  }
  return payload;
}

function drawForecast(data) {
  const historyDates = data.history.map((row) => row.date);
  const forecastDates = data.forecast.map((row) => row.date);
  Plotly.react("forecastPlot", [
    {
      x: historyDates,
      y: data.history.map((row) => row.actual),
      type: "scatter",
      mode: "lines",
      name: "Actual sales",
      line: { color: "#2563eb", width: 3 },
    },
    {
      x: forecastDates,
      y: data.forecast.map((row) => row.upper),
      type: "scatter",
      mode: "lines",
      name: "Upper range",
      line: { width: 0 },
      showlegend: false,
    },
    {
      x: forecastDates,
      y: data.forecast.map((row) => row.lower),
      type: "scatter",
      mode: "lines",
      name: "Confidence range",
      fill: "tonexty",
      fillcolor: "rgba(37, 99, 235, 0.16)",
      line: { width: 0 },
    },
    {
      x: forecastDates,
      y: data.forecast.map((row) => row.forecast),
      type: "scatter",
      mode: "lines+markers",
      name: "Forecast",
      line: { color: "#0f9f6e", width: 3 },
      marker: { size: 5 },
    },
  ], layout("Sales", true), config());
}

function drawProducts(data) {
  Plotly.react("productPlot", [{
    x: data.products.map((row) => row.sales),
    y: data.products.map((row) => row.product),
    type: "bar",
    orientation: "h",
    marker: { color: "#0f9f6e" },
  }], layout("Revenue", false), config());
}

function drawSeasonality(data) {
  Plotly.react("seasonalityPlot", [{
    x: data.seasonality.map((row) => row.month),
    y: data.seasonality.map((row) => row.sales),
    type: "bar",
    marker: { color: "#d97706" },
  }], layout("Average sales", false), config());
}

function layout(yTitle, legend) {
  return {
    margin: { l: 58, r: 24, t: 26, b: 48 },
    paper_bgcolor: "rgba(0,0,0,0)",
    plot_bgcolor: "rgba(0,0,0,0)",
    font: { color: "#172033", family: "Inter, sans-serif" },
    yaxis: { title: yTitle, gridcolor: "#e8edf5", zerolinecolor: "#d8dee9" },
    xaxis: { gridcolor: "#eef2f7", zerolinecolor: "#d8dee9" },
    showlegend: legend,
    legend: { orientation: "h", y: 1.14, x: 0 },
  };
}

function config() {
  return { responsive: true, displayModeBar: false };
}

ReactDOM.createRoot(document.getElementById("root")).render(React.createElement(App));

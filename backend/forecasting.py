from __future__ import annotations

from dataclasses import dataclass
from io import StringIO
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


DATA_DIR = Path(__file__).resolve().parent.parent / "data"
SAMPLE_DATA_PATH = DATA_DIR / "sample_sales.csv"


DATE_COLUMNS = ("date", "order_date", "week", "ds", "transaction_date")
SALES_COLUMNS = ("sales", "weekly_sales", "revenue", "amount", "total", "y")
PRODUCT_COLUMNS = ("product", "item", "category", "department", "store", "sku")


@dataclass(frozen=True)
class NormalizedColumns:
    date: str
    sales: str
    product: str | None


def load_sample_data() -> pd.DataFrame:
    return normalize_sales_frame(pd.read_csv(SAMPLE_DATA_PATH))


def load_uploaded_csv(raw: bytes) -> pd.DataFrame:
    frame = pd.read_csv(StringIO(raw.decode("utf-8-sig")))
    return normalize_sales_frame(frame)


def normalize_sales_frame(frame: pd.DataFrame) -> pd.DataFrame:
    if frame.empty:
        raise ValueError("CSV is empty.")

    columns = _detect_columns(frame)
    normalized = pd.DataFrame(
        {
            "date": pd.to_datetime(frame[columns.date], errors="coerce"),
            "sales": pd.to_numeric(frame[columns.sales], errors="coerce"),
        }
    )
    normalized["product"] = (
        frame[columns.product].astype(str).str.strip()
        if columns.product
        else "All products"
    )
    normalized = normalized.dropna(subset=["date", "sales"])
    if normalized.empty:
        raise ValueError("No valid sales rows found after parsing dates and sales values.")

    normalized["product"] = normalized["product"].replace({"": "Uncategorized"})
    normalized = normalized.sort_values("date")
    return normalized


def build_dashboard_payload(frame: pd.DataFrame, periods: int = 12, model: str = "Prophet") -> dict[str, Any]:
    weekly = (
        frame.set_index("date")
        .groupby(pd.Grouper(freq="W-MON"))["sales"]
        .sum()
        .reset_index()
        .dropna()
    )
    if len(weekly) < 4:
        raise ValueError("At least four dated sales periods are required for forecasting.")

    forecast = _seasonal_forecast(weekly, periods=periods)
    current_revenue = float(frame["sales"].sum())
    previous_total = float(weekly["sales"].iloc[-min(periods, len(weekly)) :].sum())
    forecast_total = float(forecast["forecast"].sum())
    growth = ((forecast_total - previous_total) / previous_total * 100) if previous_total else 0.0

    product_summary = (
        frame.groupby("product", as_index=False)["sales"]
        .sum()
        .sort_values("sales", ascending=False)
        .head(8)
    )
    monthly = (
        frame.assign(month=frame["date"].dt.month_name().str.slice(stop=3))
        .groupby(frame["date"].dt.month)["sales"]
        .mean()
        .reindex(range(1, 13), fill_value=0)
    )
    seasonality = pd.DataFrame(
        {
            "month": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
            "sales": monthly.to_numpy(dtype=float),
        }
    )

    return {
        "model": model,
        "kpis": {
            "revenue": round(current_revenue, 2),
            "forecastRevenue": round(forecast_total, 2),
            "growth": round(growth, 2),
            "products": int(frame["product"].nunique()),
        },
        "history": _records(weekly.rename(columns={"sales": "actual"})),
        "forecast": _records(forecast),
        "products": _records(product_summary),
        "seasonality": _records(seasonality),
        "insights": _build_insights(frame, weekly, forecast, product_summary),
    }


def forecast_csv(payload: dict[str, Any]) -> str:
    frame = pd.DataFrame(payload["forecast"])
    return frame.to_csv(index=False)


def _detect_columns(frame: pd.DataFrame) -> NormalizedColumns:
    lookup = {column.lower().strip().replace(" ", "_"): column for column in frame.columns}

    def find(candidates: tuple[str, ...]) -> str | None:
        for candidate in candidates:
            if candidate in lookup:
                return lookup[candidate]
        return None

    date = find(DATE_COLUMNS)
    sales = find(SALES_COLUMNS)
    product = find(PRODUCT_COLUMNS)

    if not date or not sales:
        raise ValueError(
            "CSV must include date and sales columns. Try columns like Date/Sales/Product or ds/y/product."
        )
    return NormalizedColumns(date=date, sales=sales, product=product)


def _seasonal_forecast(weekly: pd.DataFrame, periods: int) -> pd.DataFrame:
    y = weekly["sales"].to_numpy(dtype=float)
    x = np.arange(len(y), dtype=float)
    slope, intercept = np.polyfit(x, y, deg=1)
    seasonal_window = min(12, max(4, len(y) // 2))
    centered = y - (slope * x + intercept)
    pattern = centered[-seasonal_window:]

    future_x = np.arange(len(y), len(y) + periods, dtype=float)
    future_dates = pd.date_range(weekly["date"].max() + pd.Timedelta(weeks=1), periods=periods, freq="W-MON")
    seasonal = np.resize(pattern, periods)
    forecast = np.maximum(slope * future_x + intercept + seasonal, 0)

    return pd.DataFrame(
        {
            "date": future_dates,
            "forecast": forecast.round(2),
            "lower": np.maximum(forecast * 0.88, 0).round(2),
            "upper": (forecast * 1.12).round(2),
        }
    )


def _build_insights(
    frame: pd.DataFrame,
    weekly: pd.DataFrame,
    forecast: pd.DataFrame,
    product_summary: pd.DataFrame,
) -> list[str]:
    best_product = product_summary.iloc[0] if not product_summary.empty else None
    recent_avg = weekly["sales"].tail(4).mean()
    previous_avg = weekly["sales"].tail(8).head(4).mean() if len(weekly) >= 8 else weekly["sales"].mean()
    direction = "upward" if recent_avg >= previous_avg else "downward"
    peak_month = frame.assign(month=frame["date"].dt.month_name()).groupby("month")["sales"].sum().idxmax()

    insights = [
        f"Recent weekly sales are trending {direction} versus the previous period.",
        f"{peak_month} is the strongest seasonal month in the available data.",
        f"The next forecast window projects {forecast['forecast'].sum():,.0f} in revenue.",
    ]
    if best_product is not None:
        insights.insert(1, f"{best_product['product']} is the top product segment by revenue.")
    return insights


def _records(frame: pd.DataFrame) -> list[dict[str, Any]]:
    result = frame.copy()
    for column in result.columns:
        if np.issubdtype(result[column].dtype, np.datetime64):
            result[column] = result[column].dt.strftime("%Y-%m-%d")
    return result.to_dict(orient="records")

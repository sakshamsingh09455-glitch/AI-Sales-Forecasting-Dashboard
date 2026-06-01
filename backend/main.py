from __future__ import annotations

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles

from .forecasting import build_dashboard_payload, forecast_csv, load_sample_data, load_uploaded_csv


app = FastAPI(title="AI Sales Forecasting Dashboard", version="1.0.0")

state = {"frame": load_sample_data(), "last_payload": None}


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/dashboard")
def dashboard(periods: int = 12, model: str = "Prophet") -> dict:
    try:
        payload = build_dashboard_payload(state["frame"], periods=_bounded_periods(periods), model=model)
        state["last_payload"] = payload
        return payload
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/upload")
async def upload_sales_csv(
    file: UploadFile = File(...),
    periods: int = Form(12),
    model: str = Form("Prophet"),
) -> dict:
    if not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Please upload a CSV file.")
    try:
        state["frame"] = load_uploaded_csv(await file.read())
        payload = build_dashboard_payload(state["frame"], periods=_bounded_periods(periods), model=model)
        state["last_payload"] = payload
        return payload
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=400, detail="CSV must be UTF-8 encoded.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/export")
def export_forecast() -> Response:
    payload = state["last_payload"] or build_dashboard_payload(state["frame"])
    return Response(
        content=forecast_csv(payload),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=forecast.csv"},
    )


def _bounded_periods(periods: int) -> int:
    return max(4, min(periods, 52))


app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")

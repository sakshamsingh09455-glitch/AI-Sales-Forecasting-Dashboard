# AI Sales Forecasting Dashboard

A full-stack sales forecasting dashboard with a React frontend, FastAPI backend, Plotly visualizations, CSV upload, KPI cards, trend analysis, seasonal forecasting, product-wise insights, and forecast export.

## Quick Start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000).

## CSV Format

The upload endpoint accepts common sales dataset column names and maps them automatically:

- Date: `date`, `order_date`, `week`, `ds`
- Sales: `sales`, `weekly_sales`, `revenue`, `amount`, `y`
- Product: `product`, `item`, `category`, `department`, `store`

Recommended Kaggle datasets:

- Walmart Sales Dataset
- Rossmann Store Sales

## Model Notes

The UI includes Prophet, XGBoost, and LSTM model options. This starter app ships with a fast statistical forecasting fallback implemented with NumPy so it runs locally without heavyweight ML installs. The backend response includes the selected model name and can be extended in `backend/forecasting.py` to call Prophet, XGBoost, or TensorFlow when those libraries are installed.

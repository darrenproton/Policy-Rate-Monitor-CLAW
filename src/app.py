"""
app.py — FastAPI web application for BIS Policy Rate Monitor.

Run from project root:
    uvicorn src.app:app --reload

Endpoints:
    GET /                    → Interactive frontend (src/static/index.html)
    GET /api/countries       → All unique countries in dataset
    GET /api/summary         → Latest rate snapshot (JSON)
    GET /api/timeseries      → Historical time series (JSON)
    GET /api/summary.csv     → Summary as downloadable CSV
    GET /api/summary.json    → Summary as downloadable JSON
    GET /api/report          → Generated report.md as HTML
"""

from __future__ import annotations

import io
import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

from src.fetcher import fetch_data
from src.parser import parse_csv
from src.analysis import (
    COUNTRY_ALIASES,
    get_timeseries,
    latest_snapshot,
    resolve_country,
)
from src.report import generate_report

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Application state
# ---------------------------------------------------------------------------

_STATE: dict = {
    "df": None,
    "report": None,
}

_STATIC_DIR = Path(__file__).parent / "static"
_OUT_DIR = Path("out")


# ---------------------------------------------------------------------------
# Lifespan — startup / shutdown
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load data and generate report on startup."""
    logger.info("=== BIS Policy Rate Monitor starting up ===")
    try:
        csv_path = fetch_data(cache_dir="data")
        logger.info("Data fetched: %s", csv_path)

        df = parse_csv(str(csv_path))
        logger.info("Data parsed: %d rows, %d countries", len(df), df["country_code"].nunique())
        _STATE["df"] = df

        report_result = generate_report(df, output_dir=str(_OUT_DIR))
        _STATE["report"] = report_result
        logger.info("Report generated: %s", report_result.get("report_path"))

    except Exception as exc:
        logger.error("Startup error: %s", exc, exc_info=True)
        # Don't crash the app on startup failure — endpoints will return 503

    yield
    logger.info("=== BIS Policy Rate Monitor shutting down ===")


# ---------------------------------------------------------------------------
# FastAPI application
# ---------------------------------------------------------------------------

app = FastAPI(
    title="BIS Policy Rate Monitor",
    description="Central bank policy rates from the BIS bulk download.",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS — allow all origins for development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get_df() -> pd.DataFrame:
    """Return the loaded DataFrame or raise 503."""
    df = _STATE.get("df")
    if df is None:
        raise HTTPException(status_code=503, detail="Data not yet loaded. Please retry.")
    return df


def _resolve_countries(countries_param: str) -> list[str]:
    """Split comma-separated country param and apply aliases."""
    raw = [c.strip().upper() for c in countries_param.split(",") if c.strip()]
    return [COUNTRY_ALIASES.get(c, c) for c in raw]


def _snapshot_to_serialisable(snapshot: pd.DataFrame) -> list[dict]:
    """Convert snapshot DataFrame to JSON-serialisable list of dicts.

    Handles Timestamps (→ ISO strings), NaN floats (→ None), and
    the analysis.py column naming (latest_date, latest_rate, etc.).
    """
    records = snapshot.to_dict(orient="records")
    for rec in records:
        for k, v in list(rec.items()):
            if isinstance(v, pd.Timestamp):
                rec[k] = v.isoformat()
            elif isinstance(v, float) and pd.isna(v):
                rec[k] = None
            elif hasattr(v, 'item'):  # numpy scalars
                rec[k] = v.item()
    return records


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def index():
    """Serve the static frontend."""
    index_path = _STATIC_DIR / "index.html"
    if index_path.exists():
        return HTMLResponse(content=index_path.read_text(encoding="utf-8"))
    # Fallback minimal page if static file not yet present
    return HTMLResponse(content="""
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>BIS Policy Rate Monitor</title>
  <style>
    body { font-family: sans-serif; max-width: 800px; margin: 40px auto; padding: 0 20px; }
    h1 { color: #1a1a2e; }
    a { color: #0066cc; }
  </style>
</head>
<body>
  <h1>BIS Policy Rate Monitor</h1>
  <p>Frontend not yet available. Use the API directly:</p>
  <ul>
    <li><a href="/api/countries">/api/countries</a> — All countries</li>
    <li><a href="/api/summary">/api/summary</a> — Latest snapshot</li>
    <li><a href="/api/timeseries">/api/timeseries</a> — Time series</li>
    <li><a href="/api/report">/api/report</a> — Report</li>
    <li><a href="/docs">/docs</a> — API docs</li>
  </ul>
</body>
</html>
""")


@app.get("/api/countries")
async def get_countries():
    """Return all unique countries in the dataset, sorted by name."""
    df = _get_df()
    countries = (
        df[["country_code", "country_name"]]
        .drop_duplicates()
        .sort_values("country_name")
        .rename(columns={"country_code": "code", "country_name": "name"})
        .to_dict(orient="records")
    )
    return countries


@app.get("/api/summary")
async def get_summary(
    countries: str = Query(
        default="US,XM,GB,JP,CH",
        description="Comma-separated country codes (e.g. US,XM,GB,JP,CH). EA is aliased to XM.",
    )
):
    """Return the latest policy rate snapshot for the requested countries."""
    df = _get_df()
    country_list = _resolve_countries(countries)

    # Validate — check each code exists
    available = set(df["country_code"].unique())
    bad = [c for c in country_list if c not in available]
    if bad:
        raise HTTPException(
            status_code=404,
            detail=f"Country code(s) not found: {bad}. Use /api/countries for valid codes.",
        )

    snapshot = latest_snapshot(df, country_list)
    if snapshot.empty:
        raise HTTPException(status_code=400, detail="No data available for requested countries.")

    return _snapshot_to_serialisable(snapshot)


@app.get("/api/timeseries")
async def get_timeseries_endpoint(
    countries: str = Query(
        default="US,XM,GB,JP,CH",
        description="Comma-separated country codes.",
    ),
    start: Optional[str] = Query(default=None, description="Start date (ISO format, e.g. 2015-01-01)"),
    end: Optional[str] = Query(default=None, description="End date (ISO format)"),
):
    """Return historical time series for the requested countries."""
    df = _get_df()
    country_list = _resolve_countries(countries)

    available = set(df["country_code"].unique())
    bad = [c for c in country_list if c not in available]
    if bad:
        raise HTTPException(
            status_code=404,
            detail=f"Country code(s) not found: {bad}. Use /api/countries for valid codes.",
        )

    results = []
    for code in country_list:
        try:
            ts = get_timeseries(df, code, start=start, end=end)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

        for _, row in ts.iterrows():
            date_val = row["date"]
            results.append({
                "country_code": row["country_code"],
                "country_name": row["country_name"],
                "date": date_val.isoformat() if pd.notna(date_val) else None,
                "rate": float(row["rate"]) if pd.notna(row["rate"]) else None,
            })

    return results


@app.get("/api/summary.csv")
async def get_summary_csv(
    countries: str = Query(default="US,XM,GB,JP,CH"),
):
    """Return latest snapshot as a downloadable CSV file."""
    df = _get_df()
    country_list = _resolve_countries(countries)

    available = set(df["country_code"].unique())
    bad = [c for c in country_list if c not in available]
    if bad:
        raise HTTPException(
            status_code=404,
            detail=f"Country code(s) not found: {bad}.",
        )

    snapshot = latest_snapshot(df, country_list)
    if snapshot.empty:
        raise HTTPException(status_code=400, detail="No data available.")

    buf = io.StringIO()
    snapshot.to_csv(buf, index=False)
    buf.seek(0)

    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=summary.csv"},
    )


@app.get("/api/summary.json")
async def get_summary_json(
    countries: str = Query(default="US,XM,GB,JP,CH"),
):
    """Return latest snapshot as a downloadable JSON file."""
    df = _get_df()
    country_list = _resolve_countries(countries)

    available = set(df["country_code"].unique())
    bad = [c for c in country_list if c not in available]
    if bad:
        raise HTTPException(
            status_code=404,
            detail=f"Country code(s) not found: {bad}.",
        )

    snapshot = latest_snapshot(df, country_list)
    if snapshot.empty:
        raise HTTPException(status_code=400, detail="No data available.")

    payload = json.dumps(_snapshot_to_serialisable(snapshot), indent=2)
    return Response(
        content=payload,
        media_type="application/json",
        headers={"Content-Disposition": "attachment; filename=summary.json"},
    )


@app.get("/api/report", response_class=HTMLResponse)
async def get_report():
    """Serve the generated report.md as HTML."""
    # report.py may write to report.md or report_md depending on the version
    report_md_path = _OUT_DIR / "report.md"
    # Also check the key used by the other agent's generate_report return value
    report_result = _STATE.get("report") or {}
    if isinstance(report_result, dict):
        alt_path = report_result.get("report_md") or report_result.get("report_path")
        if alt_path:
            alt = Path(str(alt_path))
            if alt.exists():
                report_md_path = alt

    if not report_md_path.exists():
        raise HTTPException(status_code=404, detail="Report not yet generated.")

    md_content = report_md_path.read_text(encoding="utf-8")

    # Convert markdown to HTML if markdown package available
    try:
        import markdown as md_lib
        html_body = md_lib.markdown(md_content, extensions=["tables"])
    except ImportError:
        # Fallback: wrap in <pre>
        html_body = f"<pre>{md_content}</pre>"

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>BIS Policy Rate Report</title>
  <style>
    body {{ font-family: sans-serif; max-width: 900px; margin: 40px auto; padding: 0 20px; }}
    table {{ border-collapse: collapse; width: 100%; }}
    th, td {{ border: 1px solid #ddd; padding: 8px 12px; text-align: left; }}
    th {{ background: #f2f2f2; font-weight: bold; }}
    tr:nth-child(even) {{ background: #fafafa; }}
    h1 {{ color: #1a1a2e; }}
    a {{ color: #0066cc; }}
  </style>
</head>
<body>
{html_body}
</body>
</html>"""
    return HTMLResponse(content=html)

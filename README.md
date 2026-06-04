# BIS Policy Rate Monitor

A web application that downloads, parses, and visualises central bank policy interest rates published by the [Bank for International Settlements](https://www.bis.org/).

**Live features:**
- Interactive canvas chart with click-drag zoom, zoom buttons, and hover tooltips
- REST API for programmatic access to rate summaries and time series
- Auto-downloads the latest BIS data on startup (no manual steps)

## Quick Start

```bash
docker compose up
```

The app will be available at **http://localhost:8347**. On first start, it downloads the BIS dataset (~4 MB compressed, ~466 MB CSV), parses it, generates output artifacts, and begins serving. This takes about 30–60 seconds.

## Architecture

```
src/
├── fetcher.py      # Download + cache BIS ZIP (24h TTL)
├── parser.py       # Parse BIS flat CSV → tidy pandas DataFrame
├── analysis.py     # Latest snapshot, timeseries, country aliases
├── report.py       # Generate CSV, JSON, chart PNG, Markdown report
├── app.py          # FastAPI web application
└── static/
    └── index.html  # Interactive frontend (vanilla JS + Canvas)
```

### Data Pipeline

1. **Fetch** — Downloads `WS_CBPOL_csv_flat.zip` from `data.bis.org`, caches locally for 24 hours
2. **Parse** — Reads the BIS flat CSV format (handles quoted fields with commas), splits compound "CODE: Label" columns, deduplicates on (country, date), retains all metadata
3. **Analyse** — Computes latest snapshot per country with change-from-previous-rate in basis points
4. **Report** — Generates `out/summary.csv`, `out/summary.json`, `out/policy_rates.png`, `out/report.md`

### API Endpoints

| Endpoint | Description |
|---|---|
| `GET /` | Interactive web UI with canvas chart |
| `GET /api/countries` | All available countries `[{code, name}, ...]` |
| `GET /api/summary?countries=US,XM,GB,JP,CH` | Latest rate snapshot with full metadata |
| `GET /api/timeseries?countries=US,XM&start=2020-01-01&end=2024-12-31` | Historical time series |
| `GET /api/summary.csv` | Downloadable CSV |
| `GET /api/summary.json` | Downloadable JSON |
| `GET /api/report` | Generated Markdown report as HTML |
| `GET /docs` | Auto-generated API documentation (Swagger) |

**Country codes:** BIS uses `XM` for the Euro area. The alias `EA` is accepted and automatically resolved to `XM`. Other ISO-3166 alpha-3 codes (e.g., `USA`, `GBR`) are also mapped.

### Interactive Chart

The chart is built with vanilla HTML5 Canvas (no chart libraries):

- **Step-function lines** — appropriate for policy rates that change discretely at central bank meetings
- **Click-and-drag box selection** — drag a rectangle on the chart to zoom into a date range
- **Zoom In / Zoom Out / Reset buttons** — adjust the visible window
- **Hover tooltips** — vertical crosshair with rate values per country at the hovered date
- **Country selection** — toggle countries via clickable chips

### Output Artifacts

All outputs include enriched metadata (unit of measure, unit multiplier, decimals, series title, publication source, compilation notes):

- `out/summary.csv` — latest snapshot table
- `out/summary.json` — same data as structured JSON
- `out/policy_rates.png` — static multi-line chart (matplotlib)
- `out/report.md` — Markdown narrative with table and key findings

## Development

```bash
# Install dependencies
pip install -r requirements.txt

# Run locally
uvicorn src.app:app --reload --port 8000

# Run tests
pytest -v
```

## Tests

43 unit tests covering:
- CSV parsing (country code splitting, date parsing, NaN handling)
- Analysis logic (change calculation in basis points, alias resolution)
- Deduplication (same country+date → keep last)

```bash
pytest -v
```

## AI Usage Note

This project was built using AI coding assistants (Claude Opus 4.6 and Claude Sonnet 4.6) orchestrated through OpenClaw. The AI tools were used to:

- **Generate the initial scaffolding** for all Python modules (`fetcher.py`, `parser.py`, `analysis.py`, `report.py`, `app.py`) and the test suite. The module interfaces were designed by the orchestrating agent, then subagents wrote the implementations.
- **Write the interactive frontend** (`index.html`) — the canvas chart drawing, mouse interaction handlers, and CSS styling were AI-generated with human-specified requirements.
- **Write unit tests** — test structure and fixtures were AI-generated.

**What was modified manually:** The orchestrating agent reviewed all generated code, fixed missing dependencies in `requirements.txt` (matplotlib was omitted by the api-and-tests agent), and verified the interactive frontend worked end-to-end using headless browser screenshots (Playwright).

**Bug caught:** The initial frontend subagent (using a different model) timed out twice without producing output — it attempted to write the ~800-line HTML file in multiple incremental steps and ran out of its execution budget. The fix was to write the frontend directly with a clearer prompt structure, resulting in a working single-pass implementation. This illustrates a real risk with AI code generation: large single-file outputs can fail silently when the model's output capacity or execution time is constrained, and you need verification (not just "it compiled") to catch it.

> **Full build story:** This repository was produced autonomously by **OpenClaw** from a single
> prompt, as a deliberate experiment. The detailed write-up — the prompt, the subagent decomposition,
> the failures and fixes, screenshots of the running app, and the token/cost breakdown ($15.20,
> 10.1M tokens) — is in **[readme-addendum.md](readme-addendum.md)**, with the full transcript under
> [`documentation/`](documentation/).

## License

This project uses publicly available data from the Bank for International Settlements. The BIS data is subject to their [terms of use](https://www.bis.org/terms_conditions.htm).

# BIS Policy Rate Monitor — Build Plan

## Data Understanding
- Source: BIS bulk download ZIP (WS_CBPOL_csv_flat.zip) → ~729K rows, 18 columns
- Daily frequency, 50 countries, data from ~1999 onwards
- Key columns: REF_AREA (country code), TIME_PERIOD (date), OBS_VALUE (rate), plus rich metadata (UNIT_MEASURE, UNIT_MULT, DECIMALS, TITLE, SOURCE_REF, COMPILATION, OBS_STATUS, etc.)
- Euro area code is `XM` (not `EA` as exercise suggests) — we'll alias EA→XM

## Architecture
```
bis-policy-rate-monitor/
├── src/
│   ├── __init__.py
│   ├── fetcher.py          # Download + cache ZIP from BIS
│   ├── parser.py           # Parse CSV, tidy data, dedupe
│   ├── analysis.py         # Latest snapshot, change calculations
│   ├── report.py           # Generate markdown report + static PNG chart
│   ├── app.py              # FastAPI web application
│   └── static/
│       └── index.html      # Interactive frontend with canvas chart
├── tests/
│   ├── test_parser.py
│   ├── test_analysis.py
│   └── test_dedupe.py
├── out/                    # Generated artifacts
├── data/                   # Downloaded data (gitignored except .gitkeep)
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── pyproject.toml
├── README.md
└── exercise.md
```

## API Endpoints (FastAPI)
- `GET /` → serves interactive web UI
- `GET /api/summary?countries=US,XM,GB,JP,CH` → JSON summary with metadata
- `GET /api/timeseries?country=US&start=2015-01-01` → full time series JSON
- `GET /api/report` → generated HTML report
- `GET /api/summary.csv` → CSV download of summary
- `GET /api/summary.json` → JSON download of summary

## Interactive Chart (Frontend)
- Vanilla JS + HTML5 Canvas (no heavy frameworks — shows skill)
- Multi-country line chart with date axis
- Click-drag box-selection to zoom into date range
- Zoom in/out buttons
- Country selector checkboxes
- Responsive, clean design

## Build Decomposition → Subagents
1. **Core Python package** (parser, analysis, fetcher, report generation)
2. **FastAPI app + frontend** (API endpoints + interactive canvas chart)
3. **Tests**
4. **Docker + deployment**
5. **Verification** (curl endpoints + headless browser screenshots)

## Key Decisions
- FastAPI over Flask (async, auto-docs, modern)
- Vanilla JS canvas for chart (shows understanding, no library dependency)
- matplotlib for static PNG generation
- Country alias mapping: EA→XM for convenience
- Default countries: US, XM(Euro area), GB, JP, CH
- Default start date: 2015-01-01

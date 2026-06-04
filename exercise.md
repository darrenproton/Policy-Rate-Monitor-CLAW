# Senior Data and Analytics Engineer — Exercise and Panel Presentation

At the start of your interview with the MED IT team Panel, you will be invited to deliver a presentation on the topic outlined below.

Your presentation to the Selection Panel should last no more than 10 minutes (which is a hard time limit). This will be followed by a Q&A session from the panel members.

Please prepare PowerPoint slides (4-5 approx.) to support your presentation and share these with us ahead of your interview, so that we can circulate the slide deck to the Panel.

In order for the Panel to be able to see your slides, you will be required to share your screen. Please liaise with Nicole should you wish to have a call to practice sharing your screen ahead of your interview.

## Exercise

**Interview programming task: BIS Policy Rate Monitor (data ingestion → tidy dataset → report)**

Build a small tool called BIS Policy Rate Monitor. It must:

1. discover and download the latest "Central bank policy rates (CSV, flat)" ZIP from the BIS Data Portal Bulk downloads page,
2. parse and tidy the data,
3. compute a "latest snapshot" summary for a list of countries, and
4. generate a short report (markdown or html) with one chart.

You may use coding copilots. Include a short note on how you used them and what you verified manually.

## Deliverables (what we would like you to submit)

1. **Source code repository** (zip or git link) with:
   - `src/` or package module(s)
   - `README.md`

2. **Generated outputs** (committed or attached):
   - `out/summary.csv`
   - `out/summary.json`
   - `out/policy_rates.png`
   - `out/report.md` or `out/report.html`
   - enrich with the attribute data associated with the time series, e.g. decimals, series titles, unit multiplier, etc.

3. **Tests:**
   - at least 3 unit tests (e.g. parsing, change calculation, dedupe)

4. **A short AI usage note** (1–2 paragraphs) in the README:
   - which copilot(s) were used
   - what was generated vs what was modified
   - one example of a bug/risk you caught from copilot output

- **Language:** Python recommended

## Required interface (pick one)

### Option A: CLI (recommended)

Provide a CLI such as:

```bash
# 1) download + cache
bis-prates fetch

# 2) transform
bis-prates transform

# 3) report for a set of countries
bis-prates report --countries "US,EA,GB,JP,CH" --start "2015-01-01"
```

### Option B: Small HTTP service

A minimal API (FastAPI/Flask/etc.) with endpoints:

- `GET /summary?countries=US,EA,GB`
- `GET /timeseries?country=US`
- plus a `make report` script

## Optional extensions (choose only if you have time and fun)

### Extension 1: Use BIS SDMX API metadata

- Pull a codelist (countries/areas) or dataflow metadata via the BIS SDMX API documentation site (stats.bis.org).
- Validate that requested country codes exist and provide "did you mean" suggestions.
- Use the pysdmx library (pysdmx, a LinkageX resource · sdmx.io)

### Extension 2: Join with BIS central bankers' speeches (mini NLP)

- BIS provides a downloadable extract of speeches since 1996, and mentions programmatic access via the open-source library gingado.
- For speeches in the last 2 years:
  - compute frequency of terms like inflation, rate, tightening
  - add a small section to the report comparing term frequency vs observed policy-rate moves (simple correlation or just side-by-side plots)

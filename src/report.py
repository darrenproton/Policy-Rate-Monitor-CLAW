"""
report.py — Generate CSV, JSON, chart, and Markdown reports from BIS data.

The main entry point is :func:`generate_report`, which writes four artefacts
into a configurable output directory:

  out/summary.csv       — latest snapshot with all metadata columns
  out/summary.json      — same data as formatted JSON
  out/policy_rates.png  — multi-line chart of rates since *start*
  out/report.md         — Markdown narrative with table and key findings
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import List

import matplotlib
import matplotlib.dates as mdates
import matplotlib.ticker
import matplotlib.pyplot as plt
import pandas as pd

from src.analysis import DEFAULT_COUNTRIES, get_timeseries, latest_snapshot

matplotlib.use("Agg")  # non-interactive backend — safe in all environments

logger = logging.getLogger(__name__)

# Make DEFAULT_COUNTRIES importable from this module as well
_DEFAULT_COUNTRIES = DEFAULT_COUNTRIES

# Colour palette for chart lines (cycles when more countries than colours)
_LINE_COLOURS = [
    "#1f77b4",  # blue      — US
    "#d62728",  # red       — Euro area
    "#2ca02c",  # green     — UK
    "#ff7f0e",  # orange    — Japan
    "#9467bd",  # purple    — Switzerland
    "#8c564b",  # brown
    "#e377c2",  # pink
    "#7f7f7f",  # grey
    "#bcbd22",  # olive
    "#17becf",  # teal
]


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _fmt_rate(rate: float) -> str:
    """Format a rate as a percentage string, e.g. ``'5.25%'``."""
    return f"{rate:.2f}%"


def _fmt_bps(bps: float) -> str:
    """Format basis points with a sign, e.g. ``'+25'`` or ``'-50'``."""
    sign = "+" if bps >= 0 else ""
    return f"{sign}{bps:.0f}"


def _make_chart(
    df: pd.DataFrame,
    countries: List[str],
    start: str,
    output_path: Path,
) -> None:
    """Generate and save a multi-line policy rate PNG chart.

    Parameters
    ----------
    df:
        Full parsed DataFrame.
    countries:
        List of canonical country codes to plot.
    start:
        ISO-8601 start date for the x-axis.
    output_path:
        Destination file path for the PNG.
    """
    fig, ax = plt.subplots(figsize=(12, 6))
    plotted_any = False

    for idx, code in enumerate(countries):
        try:
            ts = get_timeseries(df, code, start=start)
        except (KeyError, ValueError) as exc:
            logger.warning("Skipping chart line for %s: %s", code, exc)
            continue

        if ts.empty:
            continue

        country_name = ts["country_name"].iloc[0] if "country_name" in ts.columns else code
        colour = _LINE_COLOURS[idx % len(_LINE_COLOURS)]

        ax.plot(
            ts["date"],
            ts["rate"],
            label=f"{code} – {country_name}",
            color=colour,
            linewidth=1.8,
            drawstyle="steps-post",  # policy rates are step functions
        )
        plotted_any = True

    if not plotted_any:
        logger.warning("No data to plot — chart will be empty")

    # Styling
    ax.set_title("Central Bank Policy Rates", fontsize=16, fontweight="bold", pad=14)
    ax.set_xlabel("Date", fontsize=11)
    ax.set_ylabel("Rate (% per year)", fontsize=11)

    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.xaxis.set_minor_locator(mdates.MonthLocator(bymonth=[4, 7, 10]))
    fig.autofmt_xdate(rotation=45, ha="right")

    ax.yaxis.set_major_formatter(matplotlib.ticker.FormatStrFormatter("%.1f%%"))
    ax.grid(which="major", linestyle="--", linewidth=0.6, alpha=0.7)
    ax.grid(which="minor", linestyle=":",  linewidth=0.4, alpha=0.4)

    ax.legend(loc="upper right", fontsize=9, framealpha=0.9, edgecolor="#cccccc")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    plt.tight_layout()
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    logger.info("Chart saved: %s", output_path)


def _make_markdown(
    snapshot: pd.DataFrame,
    chart_filename: str,
    generated_at: str,
) -> str:
    """Build the full Markdown report as a string.

    Parameters
    ----------
    snapshot:
        Output of :func:`~src.analysis.latest_snapshot`.
    chart_filename:
        Filename (not full path) of the saved chart PNG.
    generated_at:
        Human-readable UTC timestamp string.

    Returns
    -------
    str
        Complete Markdown document.
    """
    lines: list[str] = []

    lines.append("# Central Bank Policy Rate Monitor\n")
    lines.append(f"*Generated: {generated_at}*\n")
    lines.append(
        "> **Data source:** Bank for International Settlements (BIS) — "
        "[Central bank policy rates](https://data.bis.org/topics/CBPOL) "
        "(dataset WS_CBPOL)\n"
    )
    lines.append("---\n")

    # Chart
    lines.append("## Policy Rate Chart\n")
    lines.append(f"![Central Bank Policy Rates]({chart_filename})\n")

    # Summary table
    lines.append("## Latest Rates Summary\n")
    headers = ["Country", "Code", "Latest Date", "Rate (%)", "Prev Rate (%)", "Change (bps)"]
    lines.append("| " + " | ".join(headers) + " |")
    lines.append("|" + "|".join(["---"] * len(headers)) + "|")

    for _, row in snapshot.iterrows():
        date_str = (
            pd.Timestamp(row["latest_date"]).strftime("%Y-%m-%d")
            if pd.notna(row["latest_date"])
            else "N/A"
        )
        cells = [
            str(row.get("country_name", "")),
            str(row.get("country_code", "")),
            date_str,
            _fmt_rate(row["latest_rate"])   if pd.notna(row.get("latest_rate"))   else "N/A",
            _fmt_rate(row["previous_rate"]) if pd.notna(row.get("previous_rate")) else "N/A",
            _fmt_bps(row["change_bps"])     if pd.notna(row.get("change_bps"))    else "N/A",
        ]
        lines.append("| " + " | ".join(cells) + " |")

    lines.append("")

    # Key findings
    lines.append("## Key Findings\n")
    if not snapshot.empty and snapshot["latest_rate"].notna().any():
        valid = snapshot.dropna(subset=["latest_rate"])
        highest = valid.loc[valid["latest_rate"].idxmax()]
        lowest  = valid.loc[valid["latest_rate"].idxmin()]

        lines.append(
            f"- **Highest rate:** {highest['country_name']} ({highest['country_code']}) "
            f"at **{_fmt_rate(highest['latest_rate'])}** "
            f"as of {pd.Timestamp(highest['latest_date']).strftime('%Y-%m-%d')}"
        )
        lines.append(
            f"- **Lowest rate:** {lowest['country_name']} ({lowest['country_code']}) "
            f"at **{_fmt_rate(lowest['latest_rate'])}** "
            f"as of {pd.Timestamp(lowest['latest_date']).strftime('%Y-%m-%d')}"
        )

        if snapshot["change_bps"].notna().any():
            biggest = valid.loc[valid["change_bps"].abs().idxmax()]
            direction = "cut" if biggest["change_bps"] < 0 else "hike"
            lines.append(
                f"- **Biggest recent change:** {biggest['country_name']} "
                f"({biggest['country_code']}) — "
                f"**{_fmt_bps(biggest['change_bps'])} bps** ({direction})"
            )

    lines.append("")

    # Notes
    lines.append("## Notes\n")
    lines.append(
        "- Rates are end-of-period daily observations.\n"
        "- *Previous rate* is the last **distinct** rate value before the current plateau.\n"
        "- Change is expressed in basis points (1 bps = 0.01 percentage points).\n"
        "- Euro area is identified by BIS code **XM** (European Central Bank);\n"
        "  the alias `EA` is also accepted.\n"
        "- All times UTC.\n"
    )
    lines.append(
        "\n*Source: Bank for International Settlements — "
        "https://data.bis.org/topics/CBPOL*\n"
    )

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def generate_report(
    df: pd.DataFrame,
    countries: List[str] = _DEFAULT_COUNTRIES,
    start: str = "2015-01-01",
    output_dir: str = "out",
) -> dict[str, Path]:
    """Generate all report artefacts and write them to *output_dir*.

    Produces:

    * ``summary.csv``      — latest snapshot with all metadata columns
    * ``summary.json``     — same data as nicely-formatted JSON
    * ``policy_rates.png`` — multi-line chart of policy rates since *start*
    * ``report.md``        — Markdown report with table and key findings

    Parameters
    ----------
    df:
        Full parsed DataFrame from :func:`~src.parser.parse_csv`.
    countries:
        Country codes (BIS canonical or aliases) to include.
    start:
        ISO-8601 start date for the time-series chart.
    output_dir:
        Directory where output files are written.  Created if absent.

    Returns
    -------
    dict[str, Path]
        ``{"summary_csv": Path, "summary_json": Path,
           "chart": Path, "report_md": Path}``
    """
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    # 1 — Latest snapshot
    logger.info("Building snapshot for: %s", countries)
    snapshot = latest_snapshot(df, countries)

    # 2 — summary.csv
    csv_path = out_dir / "summary.csv"
    snapshot.to_csv(csv_path, index=False)
    logger.info("Saved: %s", csv_path)

    # 3 — summary.json
    json_path = out_dir / "summary.json"
    snap_json = snapshot.copy()
    # Convert Timestamps to ISO strings for JSON serialisation
    for col in snap_json.select_dtypes(include=["datetime64[ns]", "datetimetz"]).columns:
        snap_json[col] = snap_json[col].dt.strftime("%Y-%m-%d")

    json_payload = {
        "generated_at": generated_at,
        "data_source":  "Bank for International Settlements (BIS) — WS_CBPOL",
        "countries":    snap_json.to_dict(orient="records"),
    }
    with open(json_path, "w", encoding="utf-8") as fh:
        json.dump(json_payload, fh, indent=2, ensure_ascii=False, default=str)
    logger.info("Saved: %s", json_path)

    # 4 — Chart
    chart_path = out_dir / "policy_rates.png"
    _make_chart(df, list(snapshot["country_code"]), start, chart_path)

    # 5 — report.md
    md_path = out_dir / "report.md"
    md_content = _make_markdown(snapshot, chart_path.name, generated_at)
    md_path.write_text(md_content, encoding="utf-8")
    logger.info("Saved: %s", md_path)

    return {
        "summary_csv":  csv_path.resolve(),
        "summary_json": json_path.resolve(),
        "chart":        chart_path.resolve(),
        "report_md":    md_path.resolve(),
    }

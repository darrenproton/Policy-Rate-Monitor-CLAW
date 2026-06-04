"""
analysis.py — Analysis helpers for BIS policy rate data.

Functions:
    resolve_country   Normalise country codes (e.g. EA → XM)
    latest_snapshot   Most-recent rate per country, with change vs prior level
    get_timeseries    Historical rates for one country filtered by date range
"""

from __future__ import annotations

import logging
from typing import List, Optional

import pandas as pd

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Alias map: common alternate codes → canonical BIS dataset code
# ---------------------------------------------------------------------------
COUNTRY_ALIASES: dict[str, str] = {
    "EA":  "XM",   # Euro area  — BIS uses XM, not EA
    "EUR": "XM",
    "EMU": "XM",
    "UK":  "GB",   # United Kingdom
    "KOR": "KR",   # Korea
    "CHN": "CN",   # China
    "JPN": "JP",   # Japan
    "USA": "US",   # United States
    "CHE": "CH",   # Switzerland
    "AUS": "AU",   # Australia
    "CAN": "CA",   # Canada
    "NZL": "NZ",   # New Zealand
    "SWE": "SE",   # Sweden
    "NOR": "NO",   # Norway
    "DNK": "DK",   # Denmark
    "POL": "PL",   # Poland
    "CZE": "CZ",   # Czechia
    "HUN": "HU",   # Hungary
    "BRA": "BR",   # Brazil
    "MEX": "MX",   # Mexico
}

_DEFAULT_COUNTRIES: List[str] = ["US", "XM", "GB", "JP", "CH"]
DEFAULT_COUNTRIES = _DEFAULT_COUNTRIES  # public alias for importers

# Metadata columns to carry through to snapshot output
_META_COLS = [
    "unit_measure",
    "unit_mult",
    "decimals",
    "title",
    "source_ref",
    "compilation",
]


def resolve_country(code: str, df: pd.DataFrame) -> str:
    """Return the canonical country code present in *df*, applying aliases.

    Parameters
    ----------
    code:
        Raw country code from user input (e.g. ``"EA"``, ``"US"``).
        Case-insensitive.
    df:
        Parsed DataFrame with a ``country_code`` column.

    Returns
    -------
    str
        Canonical code actually present in the DataFrame.

    Raises
    ------
    KeyError
        If the code (after alias resolution) is not found in *df*.
    """
    upper = code.strip().upper()
    resolved = COUNTRY_ALIASES.get(upper, upper)
    available = set(df["country_code"].unique())
    if resolved not in available:
        raise KeyError(
            f"Country code '{code}' (resolved to '{resolved}') not found in data. "
            f"Available: {sorted(available)}"
        )
    return resolved


def latest_snapshot(
    df: pd.DataFrame,
    countries: List[str] = _DEFAULT_COUNTRIES,
) -> pd.DataFrame:
    """Return a one-row-per-country summary with the latest rate and change.

    "Previous rate" is defined as the **last distinct rate value before the
    current rate plateau** — i.e. the function walks backwards through the
    sorted time series and returns the first rate value that differs from the
    current one.  If the rate has never changed, ``previous_rate`` equals
    ``latest_rate`` and ``change_bps`` is ``0``.

    Parameters
    ----------
    df:
        Parsed DataFrame from :func:`~src.parser.parse_csv`.
    countries:
        List of country codes to include (aliases resolved automatically).

    Returns
    -------
    pd.DataFrame
        Columns: ``country_code``, ``country_name``, ``latest_date``,
        ``latest_rate``, ``previous_rate``, ``change_bps``,
        ``unit_measure``, ``unit_mult``, ``decimals``, ``title``,
        ``source_ref``, ``compilation``.
    """
    rows = []

    for raw_code in countries:
        try:
            code = resolve_country(raw_code, df)
        except KeyError as exc:
            logger.warning("Skipping country: %s", exc)
            continue

        cdf = df[df["country_code"] == code].sort_values("date")
        valid = cdf.dropna(subset=["rate"])

        if valid.empty:
            logger.warning("No valid rate data for '%s' — skipping", code)
            continue

        latest_row  = valid.iloc[-1]
        latest_rate = float(latest_row["rate"])
        latest_date = latest_row["date"]

        # Walk backwards to find the last *different* rate value
        previous_rate: float = latest_rate
        rate_array = valid["rate"].values
        for rv in rate_array[::-1]:
            if rv != latest_rate:
                previous_rate = float(rv)
                break

        change_bps = round((latest_rate - previous_rate) * 100, 4)

        row: dict = {
            "country_code":  code,
            "country_name":  latest_row.get("country_name", ""),
            "latest_date":   latest_date,
            "latest_rate":   latest_rate,
            "previous_rate": previous_rate,
            "change_bps":    change_bps,
        }

        # Attach metadata from the latest row
        for col in _META_COLS:
            row[col] = latest_row.get(col, "")

        rows.append(row)

    if not rows:
        return pd.DataFrame()

    result = pd.DataFrame(rows)
    result["latest_date"] = pd.to_datetime(result["latest_date"])
    return result.reset_index(drop=True)


def get_timeseries(
    df: pd.DataFrame,
    country: str,
    start: Optional[str] = None,
    end: Optional[str] = None,
) -> pd.DataFrame:
    """Return historical policy rate observations for a single country.

    Parameters
    ----------
    df:
        Parsed DataFrame from :func:`~src.parser.parse_csv`.
    country:
        Country code (aliases resolved automatically).
    start:
        Optional ISO-format start date, inclusive (e.g. ``"2015-01-01"``).
    end:
        Optional ISO-format end date, inclusive.

    Returns
    -------
    pd.DataFrame
        All columns from *df*, filtered to the requested country and date
        range, sorted ascending by date.

    Raises
    ------
    KeyError
        If the country code cannot be resolved.
    """
    code = resolve_country(country, df)
    ts = df[df["country_code"] == code].sort_values("date").copy()

    if start:
        ts = ts[ts["date"] >= pd.Timestamp(start)]
    if end:
        ts = ts[ts["date"] <= pd.Timestamp(end)]

    return ts.dropna(subset=["rate"]).reset_index(drop=True)

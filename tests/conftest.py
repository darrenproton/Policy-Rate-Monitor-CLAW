"""
conftest.py — Shared pytest fixtures for BIS Policy Rate Monitor tests.
"""

from __future__ import annotations

import pandas as pd
import pytest


@pytest.fixture
def sample_df() -> pd.DataFrame:
    """A small, realistic mock DataFrame matching the parsed CSV schema.

    Contains:
    - 3 countries: US, XM (Euro area), GB
    - 3 observations each, spanning 2022-2024
    - One intentional duplicate row (country_code=US, date=2024-01-01)
    """
    rows = [
        # US observations
        {
            "country_code": "US",
            "country_name": "United States",
            "date": pd.Timestamp("2022-01-01"),
            "rate": 0.25,
            "freq_code": "M",
            "freq_label": "Monthly",
            "unit_measure": "368: Per cent per year",
            "unit_mult": "0: Units",
            "decimals": "2: Two",
            "compilation": "",
            "source_ref": "Federal Reserve",
            "title": "Central bank policy rates - United States",
            "obs_status": "A: Normal value",
            "obs_conf": "F: Free",
            "supp_info_breaks": "",
        },
        {
            "country_code": "US",
            "country_name": "United States",
            "date": pd.Timestamp("2023-01-01"),
            "rate": 4.50,
            "freq_code": "M",
            "freq_label": "Monthly",
            "unit_measure": "368: Per cent per year",
            "unit_mult": "0: Units",
            "decimals": "2: Two",
            "compilation": "",
            "source_ref": "Federal Reserve",
            "title": "Central bank policy rates - United States",
            "obs_status": "A: Normal value",
            "obs_conf": "F: Free",
            "supp_info_breaks": "",
        },
        {
            "country_code": "US",
            "country_name": "United States",
            "date": pd.Timestamp("2024-01-01"),
            "rate": 5.25,
            "freq_code": "M",
            "freq_label": "Monthly",
            "unit_measure": "368: Per cent per year",
            "unit_mult": "0: Units",
            "decimals": "2: Two",
            "compilation": "",
            "source_ref": "Federal Reserve",
            "title": "Central bank policy rates - United States",
            "obs_status": "A: Normal value",
            "obs_conf": "F: Free",
            "supp_info_breaks": "",
        },
        # XM (Euro area) observations
        {
            "country_code": "XM",
            "country_name": "Euro area",
            "date": pd.Timestamp("2022-01-01"),
            "rate": 0.00,
            "freq_code": "M",
            "freq_label": "Monthly",
            "unit_measure": "368: Per cent per year",
            "unit_mult": "0: Units",
            "decimals": "2: Two",
            "compilation": "",
            "source_ref": "ECB",
            "title": "Central bank policy rates - Euro area",
            "obs_status": "A: Normal value",
            "obs_conf": "F: Free",
            "supp_info_breaks": "",
        },
        {
            "country_code": "XM",
            "country_name": "Euro area",
            "date": pd.Timestamp("2023-01-01"),
            "rate": 2.50,
            "freq_code": "M",
            "freq_label": "Monthly",
            "unit_measure": "368: Per cent per year",
            "unit_mult": "0: Units",
            "decimals": "2: Two",
            "compilation": "",
            "source_ref": "ECB",
            "title": "Central bank policy rates - Euro area",
            "obs_status": "A: Normal value",
            "obs_conf": "F: Free",
            "supp_info_breaks": "",
        },
        {
            "country_code": "XM",
            "country_name": "Euro area",
            "date": pd.Timestamp("2024-01-01"),
            "rate": 4.00,
            "freq_code": "M",
            "freq_label": "Monthly",
            "unit_measure": "368: Per cent per year",
            "unit_mult": "0: Units",
            "decimals": "2: Two",
            "compilation": "",
            "source_ref": "ECB",
            "title": "Central bank policy rates - Euro area",
            "obs_status": "A: Normal value",
            "obs_conf": "F: Free",
            "supp_info_breaks": "",
        },
        # GB (United Kingdom) observations
        {
            "country_code": "GB",
            "country_name": "United Kingdom",
            "date": pd.Timestamp("2022-01-01"),
            "rate": 0.25,
            "freq_code": "M",
            "freq_label": "Monthly",
            "unit_measure": "368: Per cent per year",
            "unit_mult": "0: Units",
            "decimals": "2: Two",
            "compilation": "",
            "source_ref": "Bank of England",
            "title": "Central bank policy rates - United Kingdom",
            "obs_status": "A: Normal value",
            "obs_conf": "F: Free",
            "supp_info_breaks": "",
        },
        {
            "country_code": "GB",
            "country_name": "United Kingdom",
            "date": pd.Timestamp("2023-01-01"),
            "rate": 3.50,
            "freq_code": "M",
            "freq_label": "Monthly",
            "unit_measure": "368: Per cent per year",
            "unit_mult": "0: Units",
            "decimals": "2: Two",
            "compilation": "",
            "source_ref": "Bank of England",
            "title": "Central bank policy rates - United Kingdom",
            "obs_status": "A: Normal value",
            "obs_conf": "F: Free",
            "supp_info_breaks": "",
        },
        {
            "country_code": "GB",
            "country_name": "United Kingdom",
            "date": pd.Timestamp("2024-01-01"),
            "rate": 5.25,
            "freq_code": "M",
            "freq_label": "Monthly",
            "unit_measure": "368: Per cent per year",
            "unit_mult": "0: Units",
            "decimals": "2: Two",
            "compilation": "",
            "source_ref": "Bank of England",
            "title": "Central bank policy rates - United Kingdom",
            "obs_status": "A: Normal value",
            "obs_conf": "F: Free",
            "supp_info_breaks": "",
        },
    ]
    return pd.DataFrame(rows)


@pytest.fixture
def sample_df_with_duplicates(sample_df) -> pd.DataFrame:
    """sample_df plus a duplicate US 2024-01-01 row with a different rate value."""
    duplicate = {
        "country_code": "US",
        "country_name": "United States",
        "date": pd.Timestamp("2024-01-01"),
        "rate": 5.50,  # Different value — dedup should keep LAST (this one)
        "freq_code": "M",
        "freq_label": "Monthly",
        "unit_measure": "368: Per cent per year",
        "unit_mult": "0: Units",
        "decimals": "2: Two",
        "compilation": "",
        "source_ref": "Federal Reserve",
        "title": "Central bank policy rates - United States",
        "obs_status": "A: Normal value",
        "obs_conf": "F: Free",
        "supp_info_breaks": "",
    }
    return pd.concat([sample_df, pd.DataFrame([duplicate])], ignore_index=True)


@pytest.fixture
def raw_csv_content() -> str:
    """Minimal raw CSV content matching the BIS flat format (for parser tests)."""
    return (
        "STRUCTURE,STRUCTURE_ID,ACTION,"
        "FREQ:Frequency,REF_AREA:Reference area,TIME_PERIOD:Time period or range,"
        "OBS_VALUE:Observation Value,UNIT_MEASURE:Unit of measure,UNIT_MULT:Unit Multiplier,"
        "TIME_FORMAT:Time Format,COMPILATION:Compilation,DECIMALS:Decimals,"
        "SOURCE_REF:Publication Source,SUPP_INFO_BREAKS:Supplemental information and breaks,"
        "TITLE:Title,OBS_STATUS:Observation Status,OBS_CONF:Observation confidentiality,"
        "OBS_PRE_BREAK:Pre-Break Observation\n"
        "dataflow,BIS:WS_CBPOL(1.0),I,"
        "D: Daily,SA: Saudi Arabia,2000-01-31,"
        "6.25,368: Per cent per year,0: Units,,From 1 Jan 2000.,4: Four,"
        "Saudi Arabian Monetary Authority,, Central bank policy rates - Saudi Arabia - Daily,A: Normal value,F: Free,\n"
        "dataflow,BIS:WS_CBPOL(1.0),I,"
        "D: Daily,US: United States,2000-02-01,"
        ",368: Per cent per year,0: Units,,Federal Reserve,4: Four,"
        "Federal Reserve,, Central bank policy rates - United States - Daily,A: Normal value,F: Free,\n"
        "dataflow,BIS:WS_CBPOL(1.0),I,"
        "D: Daily,US: United States,2000-02-02,"
        "5.50,368: Per cent per year,0: Units,,Federal Reserve,4: Four,"
        "Federal Reserve,, Central bank policy rates - United States - Daily,A: Normal value,F: Free,\n"
    )

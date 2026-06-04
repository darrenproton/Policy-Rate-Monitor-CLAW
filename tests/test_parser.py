"""
test_parser.py — Unit tests for src/parser.py

Tests:
1. parse_csv correctly splits "SA: Saudi Arabia" into code="SA", name="Saudi Arabia"
2. TIME_PERIOD is parsed as datetime
3. Empty OBS_VALUE becomes NaN (float)
4. Column schema matches expected output columns
"""

from __future__ import annotations

import io
import math
import textwrap
from pathlib import Path

import pandas as pd
import pytest

from src.parser import parse_csv


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _write_csv(tmp_path: Path, content: str) -> Path:
    """Write *content* to a temp CSV file and return its path."""
    p = tmp_path / "test.csv"
    p.write_text(textwrap.dedent(content), encoding="utf-8")
    return p


# Minimal valid CSV header
_HEADER = (
    "STRUCTURE,STRUCTURE_ID,ACTION,"
    "FREQ:Frequency,REF_AREA:Reference area,TIME_PERIOD:Time period or range,"
    "OBS_VALUE:Observation Value,UNIT_MEASURE:Unit of measure,UNIT_MULT:Unit Multiplier,"
    "TIME_FORMAT:Time Format,COMPILATION:Compilation,DECIMALS:Decimals,"
    "SOURCE_REF:Publication Source,SUPP_INFO_BREAKS:Supplemental information and breaks,"
    "TITLE:Title,OBS_STATUS:Observation Status,OBS_CONF:Observation confidentiality,"
    "OBS_PRE_BREAK:Pre-Break Observation"
)

_ROW_SA = (
    "dataflow,BIS:WS_CBPOL(1.0),I,"
    "D: Daily,SA: Saudi Arabia,2000-01-31,"
    "6.25,368: Per cent per year,0: Units,,From 1 Jan 2000.,4: Four,"
    "Saudi Arabian Monetary Authority,, Central bank policy rates - Saudi Arabia,A: Normal value,F: Free,"
)

_ROW_US_EMPTY = (
    "dataflow,BIS:WS_CBPOL(1.0),I,"
    "D: Daily,US: United States,2000-02-01,"
    ",368: Per cent per year,0: Units,,Federal Reserve,4: Four,"
    "Federal Reserve,, Central bank policy rates - United States,A: Normal value,F: Free,"
)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestCountryCodeSplit:
    """Test that REF_AREA 'CODE: Name' is correctly split."""

    def test_saudi_arabia_code(self, tmp_path):
        """parse_csv must extract country_code='SA' from 'SA: Saudi Arabia'."""
        csv_path = _write_csv(tmp_path, f"{_HEADER}\n{_ROW_SA}\n")
        df = parse_csv(str(csv_path))

        assert "country_code" in df.columns
        assert df.iloc[0]["country_code"] == "SA"

    def test_saudi_arabia_name(self, tmp_path):
        """parse_csv must extract country_name='Saudi Arabia' from 'SA: Saudi Arabia'."""
        csv_path = _write_csv(tmp_path, f"{_HEADER}\n{_ROW_SA}\n")
        df = parse_csv(str(csv_path))

        assert "country_name" in df.columns
        assert df.iloc[0]["country_name"] == "Saudi Arabia"

    def test_us_split(self, tmp_path):
        """parse_csv correctly splits US: United States."""
        csv_path = _write_csv(tmp_path, f"{_HEADER}\n{_ROW_US_EMPTY}\n")
        df = parse_csv(str(csv_path))

        assert df.iloc[0]["country_code"] == "US"
        assert df.iloc[0]["country_name"] == "United States"


class TestDateParsing:
    """Test that TIME_PERIOD is parsed as datetime."""

    def test_date_is_datetime(self, tmp_path):
        """date column must have datetime dtype."""
        csv_path = _write_csv(tmp_path, f"{_HEADER}\n{_ROW_SA}\n")
        df = parse_csv(str(csv_path))

        assert "date" in df.columns
        assert pd.api.types.is_datetime64_any_dtype(df["date"]), (
            f"Expected datetime dtype, got {df['date'].dtype}"
        )

    def test_date_value_correct(self, tmp_path):
        """DATE '2000-01-31' must parse to Timestamp('2000-01-31')."""
        csv_path = _write_csv(tmp_path, f"{_HEADER}\n{_ROW_SA}\n")
        df = parse_csv(str(csv_path))

        assert df.iloc[0]["date"] == pd.Timestamp("2000-01-31")

    def test_multiple_dates_all_parsed(self, tmp_path):
        """All date rows must parse successfully."""
        extra_row = (
            "dataflow,BIS:WS_CBPOL(1.0),I,"
            "D: Daily,SA: Saudi Arabia,2024-12-31,"
            "5.00,368: Per cent per year,0: Units,,.,4: Four,"
            "Saudi Arabian Monetary Authority,, Title,A: Normal value,F: Free,"
        )
        csv_path = _write_csv(tmp_path, f"{_HEADER}\n{_ROW_SA}\n{extra_row}\n")
        df = parse_csv(str(csv_path))

        assert df["date"].notna().all(), "All dates should be non-null"


class TestEmptyObsValue:
    """Test that empty OBS_VALUE becomes NaN."""

    def test_empty_obs_is_nan(self, tmp_path):
        """Empty OBS_VALUE cell → rate must be NaN (float)."""
        csv_path = _write_csv(tmp_path, f"{_HEADER}\n{_ROW_US_EMPTY}\n")
        df = parse_csv(str(csv_path))

        assert "rate" in df.columns
        assert math.isnan(df.iloc[0]["rate"]), (
            f"Expected NaN for empty OBS_VALUE, got {df.iloc[0]['rate']!r}"
        )

    def test_valid_obs_not_nan(self, tmp_path):
        """Non-empty OBS_VALUE '6.25' → rate must be float 6.25."""
        csv_path = _write_csv(tmp_path, f"{_HEADER}\n{_ROW_SA}\n")
        df = parse_csv(str(csv_path))

        assert df.iloc[0]["rate"] == pytest.approx(6.25)

    def test_rate_is_float_dtype(self, tmp_path):
        """rate column must have float dtype regardless of values."""
        csv_path = _write_csv(tmp_path, f"{_HEADER}\n{_ROW_SA}\n{_ROW_US_EMPTY}\n")
        df = parse_csv(str(csv_path))

        assert pd.api.types.is_float_dtype(df["rate"]), (
            f"Expected float dtype, got {df['rate'].dtype}"
        )


class TestOutputSchema:
    """Test that parse_csv produces the expected column set."""

    def test_required_columns_present(self, tmp_path):
        """Output DataFrame must have the core required columns."""
        csv_path = _write_csv(tmp_path, f"{_HEADER}\n{_ROW_SA}\n")
        df = parse_csv(str(csv_path))

        required = {"country_code", "country_name", "date", "rate"}
        missing = required - set(df.columns)
        assert not missing, f"Missing required columns: {missing}"

    def test_raw_ref_area_not_present(self, tmp_path):
        """ref_area_raw must not appear in the output (already split)."""
        csv_path = _write_csv(tmp_path, f"{_HEADER}\n{_ROW_SA}\n")
        df = parse_csv(str(csv_path))

        assert "ref_area_raw" not in df.columns
        assert "REF_AREA:Reference area" not in df.columns

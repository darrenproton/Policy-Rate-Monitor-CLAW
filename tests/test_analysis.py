"""
test_analysis.py — Unit tests for src/analysis.py

Tests:
1. latest_snapshot returns correct columns (including change_bps)
2. change_bps is calculated correctly in basis points
3. EA alias resolves to XM
4. resolve_country raises KeyError for unknown code
5. get_timeseries date filtering works correctly
6. get_timeseries returns only the requested country
"""

from __future__ import annotations

import pytest
import pandas as pd

from src.analysis import (
    COUNTRY_ALIASES,
    get_timeseries,
    latest_snapshot,
    resolve_country,
)


# ---------------------------------------------------------------------------
# resolve_country tests
# ---------------------------------------------------------------------------

class TestResolveCountry:
    """Test alias resolution and validation."""

    def test_ea_resolves_to_xm(self, sample_df):
        """EA alias must resolve to XM (Euro area)."""
        result = resolve_country("EA", sample_df)
        assert result == "XM"

    def test_xm_resolves_to_itself(self, sample_df):
        """XM (no alias needed) must resolve to XM."""
        result = resolve_country("XM", sample_df)
        assert result == "XM"

    def test_us_resolves_to_itself(self, sample_df):
        """US must resolve to US unchanged."""
        result = resolve_country("US", sample_df)
        assert result == "US"

    def test_case_insensitive(self, sample_df):
        """Country codes must be case-insensitive."""
        assert resolve_country("us", sample_df) == "US"
        assert resolve_country("gb", sample_df) == "GB"

    def test_unknown_code_raises_key_error(self, sample_df):
        """Unknown country code must raise KeyError."""
        with pytest.raises(KeyError, match="ZZ"):
            resolve_country("ZZ", sample_df)

    def test_country_aliases_contains_ea(self):
        """COUNTRY_ALIASES must contain the EA→XM mapping."""
        assert "EA" in COUNTRY_ALIASES
        assert COUNTRY_ALIASES["EA"] == "XM"


# ---------------------------------------------------------------------------
# latest_snapshot tests
# ---------------------------------------------------------------------------

class TestLatestSnapshot:
    """Test the latest_snapshot function."""

    def test_returns_dataframe(self, sample_df):
        """latest_snapshot must return a DataFrame."""
        result = latest_snapshot(sample_df, ["US"])
        assert isinstance(result, pd.DataFrame)

    def test_correct_columns_present(self, sample_df):
        """Output must include country_code, country_name, latest_date, latest_rate, change_bps."""
        result = latest_snapshot(sample_df, ["US", "XM", "GB"])
        # analysis.py uses latest_date / latest_rate / previous_rate column naming
        required_cols = {"country_code", "country_name", "latest_date", "latest_rate", "change_bps"}
        missing = required_cols - set(result.columns)
        assert not missing, f"Missing columns: {missing}"

    def test_one_row_per_country(self, sample_df):
        """Each country must appear exactly once in the snapshot."""
        countries = ["US", "XM", "GB"]
        result = latest_snapshot(sample_df, countries)
        assert len(result) == 3
        assert set(result["country_code"]) == {"US", "XM", "GB"}

    def test_latest_date_selected(self, sample_df):
        """Snapshot must show the most-recent date for each country."""
        result = latest_snapshot(sample_df, ["US"])
        us_row = result[result["country_code"] == "US"].iloc[0]
        # analysis.py uses 'latest_date' not 'date'
        assert us_row["latest_date"] == pd.Timestamp("2024-01-01")

    def test_change_bps_calculated_correctly(self, sample_df):
        """change_bps = (latest_rate - prev_rate) * 100.

        US: rates 0.25 → 4.50 → 5.25. change_bps compares latest to last *different* rate.
        latest=5.25, previous_different=4.50 → change = (5.25 - 4.50) * 100 = 75 bps
        """
        result = latest_snapshot(sample_df, ["US"])
        us_row = result[result["country_code"] == "US"].iloc[0]
        assert us_row["change_bps"] == pytest.approx(75.0)

    def test_change_bps_negative(self, sample_df):
        """change_bps must be negative when rate decreased.

        Modify sample to have a rate decrease: create XM 2024 rate < 2023 rate.
        """
        # Modify XM 2024 rate to be lower than 2023
        df = sample_df.copy()
        mask = (df["country_code"] == "XM") & (df["date"] == pd.Timestamp("2024-01-01"))
        df.loc[mask, "rate"] = 2.00  # Was 4.00, now 2.00

        result = latest_snapshot(df, ["XM"])
        xm_row = result[result["country_code"] == "XM"].iloc[0]
        # latest=2.00, previous_different=2.50 → change = (2.00 - 2.50) * 100 = -50 bps
        assert xm_row["change_bps"] == pytest.approx(-50.0)

    def test_ea_alias_works_in_snapshot(self, sample_df):
        """Requesting 'EA' must return XM data via alias."""
        result = latest_snapshot(sample_df, ["EA"])
        assert not result.empty
        assert result.iloc[0]["country_code"] == "XM"

    def test_unknown_country_skipped(self, sample_df):
        """Unknown country codes are skipped (not a crash)."""
        result = latest_snapshot(sample_df, ["US", "ZZ"])
        assert len(result) == 1
        assert result.iloc[0]["country_code"] == "US"

    def test_empty_df_returns_empty(self):
        """Empty DataFrame input returns empty output."""
        empty_df = pd.DataFrame(columns=["country_code", "country_name", "date", "rate"])
        result = latest_snapshot(empty_df, ["US"])
        assert result.empty


# ---------------------------------------------------------------------------
# get_timeseries tests
# ---------------------------------------------------------------------------

class TestGetTimeseries:
    """Test the get_timeseries function."""

    def test_returns_correct_country(self, sample_df):
        """get_timeseries must return only rows for the requested country."""
        ts = get_timeseries(sample_df, "US")
        assert set(ts["country_code"]) == {"US"}

    def test_sorted_by_date_ascending(self, sample_df):
        """Result must be sorted by date ascending."""
        ts = get_timeseries(sample_df, "US")
        dates = ts["date"].tolist()
        assert dates == sorted(dates)

    def test_start_filter(self, sample_df):
        """start parameter must exclude earlier dates."""
        ts = get_timeseries(sample_df, "US", start="2023-01-01")
        assert all(ts["date"] >= pd.Timestamp("2023-01-01"))
        assert len(ts) == 2  # 2023 and 2024

    def test_end_filter(self, sample_df):
        """end parameter must exclude later dates."""
        ts = get_timeseries(sample_df, "US", end="2022-12-31")
        assert all(ts["date"] <= pd.Timestamp("2022-12-31"))
        assert len(ts) == 1  # only 2022

    def test_start_and_end_filter(self, sample_df):
        """Both start and end applied together."""
        ts = get_timeseries(sample_df, "US", start="2023-01-01", end="2023-12-31")
        assert len(ts) == 1
        assert ts.iloc[0]["date"] == pd.Timestamp("2023-01-01")

    def test_ea_alias_in_timeseries(self, sample_df):
        """EA alias must work in get_timeseries too."""
        ts = get_timeseries(sample_df, "EA")
        assert set(ts["country_code"]) == {"XM"}
        assert not ts.empty

    def test_output_columns(self, sample_df):
        """Output must include country_code, country_name, date, rate as core columns.

        analysis.get_timeseries returns ALL columns from the DataFrame, not just 4.
        We verify the core columns are present.
        """
        ts = get_timeseries(sample_df, "US")
        required = {"country_code", "country_name", "date", "rate"}
        missing = required - set(ts.columns)
        assert not missing, f"Missing required columns in timeseries output: {missing}"

    def test_unknown_country_raises(self, sample_df):
        """Unknown country must raise KeyError."""
        with pytest.raises(KeyError):
            get_timeseries(sample_df, "ZZ")

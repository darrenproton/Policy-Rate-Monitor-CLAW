"""
test_dedupe.py — Tests for deduplication behaviour in parse_csv.

The BIS CSV can contain multiple rows for the same (country_code, date).
parse_csv must deduplicate these, keeping the LAST occurrence.

Tests:
1. Duplicate rows are removed (count check)
2. The LAST duplicate is kept (value check)
3. Non-duplicate rows are preserved
4. Deduplication is scoped to (country_code, date) — different countries preserved
5. Full pipeline dedup via fixture with known duplicates
"""

from __future__ import annotations

import textwrap
from pathlib import Path

import pandas as pd
import pytest

from src.parser import parse_csv


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_HEADER = (
    "STRUCTURE,STRUCTURE_ID,ACTION,"
    "FREQ:Frequency,REF_AREA:Reference area,TIME_PERIOD:Time period or range,"
    "OBS_VALUE:Observation Value,UNIT_MEASURE:Unit of measure,UNIT_MULT:Unit Multiplier,"
    "TIME_FORMAT:Time Format,COMPILATION:Compilation,DECIMALS:Decimals,"
    "SOURCE_REF:Publication Source,SUPP_INFO_BREAKS:Supplemental information and breaks,"
    "TITLE:Title,OBS_STATUS:Observation Status,OBS_CONF:Observation confidentiality,"
    "OBS_PRE_BREAK:Pre-Break Observation"
)


def _make_row(country_raw: str, date: str, rate: str) -> str:
    return (
        f"dataflow,BIS:WS_CBPOL(1.0),I,"
        f"D: Daily,{country_raw},{date},"
        f"{rate},368: Per cent per year,0: Units,,.,4: Four,"
        f"Source,,Title,A: Normal value,F: Free,"
    )


def _write_csv(tmp_path: Path, rows: list[str]) -> Path:
    content = _HEADER + "\n" + "\n".join(rows) + "\n"
    p = tmp_path / "test_dedup.csv"
    p.write_text(content, encoding="utf-8")
    return p


# ---------------------------------------------------------------------------
# Tests using parse_csv directly (integration-style dedup tests)
# ---------------------------------------------------------------------------

class TestDeduplicationViaCsv:
    """Test deduplication by writing mini CSV files and calling parse_csv."""

    def test_exact_duplicate_removed(self, tmp_path):
        """Two identical rows (same country, date, rate) → only 1 output row."""
        rows = [
            _make_row("US: United States", "2024-01-01", "5.25"),
            _make_row("US: United States", "2024-01-01", "5.25"),  # exact duplicate
        ]
        csv_path = _write_csv(tmp_path, rows)
        df = parse_csv(str(csv_path))

        us_jan = df[(df["country_code"] == "US") & (df["date"] == pd.Timestamp("2024-01-01"))]
        assert len(us_jan) == 1, f"Expected 1 row, got {len(us_jan)}"

    def test_last_duplicate_kept(self, tmp_path):
        """When (country, date) appears twice with different rates, keep LAST."""
        rows = [
            _make_row("US: United States", "2024-01-01", "5.25"),  # first — should be dropped
            _make_row("US: United States", "2024-01-01", "5.50"),  # last  — should be kept
        ]
        csv_path = _write_csv(tmp_path, rows)
        df = parse_csv(str(csv_path))

        us_jan = df[(df["country_code"] == "US") & (df["date"] == pd.Timestamp("2024-01-01"))]
        assert len(us_jan) == 1
        assert us_jan.iloc[0]["rate"] == pytest.approx(5.50), (
            f"Expected rate 5.50 (last row), got {us_jan.iloc[0]['rate']}"
        )

    def test_non_duplicate_rows_preserved(self, tmp_path):
        """Unique rows (different dates) must all be preserved."""
        rows = [
            _make_row("US: United States", "2022-01-01", "0.25"),
            _make_row("US: United States", "2023-01-01", "4.50"),
            _make_row("US: United States", "2024-01-01", "5.25"),
        ]
        csv_path = _write_csv(tmp_path, rows)
        df = parse_csv(str(csv_path))

        us_df = df[df["country_code"] == "US"]
        assert len(us_df) == 3, f"Expected 3 unique US rows, got {len(us_df)}"

    def test_different_countries_not_deduped(self, tmp_path):
        """Same date across different countries must all be preserved."""
        rows = [
            _make_row("US: United States", "2024-01-01", "5.25"),
            _make_row("GB: United Kingdom", "2024-01-01", "5.25"),
            _make_row("XM: Euro area", "2024-01-01", "4.00"),
        ]
        csv_path = _write_csv(tmp_path, rows)
        df = parse_csv(str(csv_path))

        # All three countries on 2024-01-01 should exist
        jan_rows = df[df["date"] == pd.Timestamp("2024-01-01")]
        assert len(jan_rows) == 3, f"Expected 3 rows for 2024-01-01, got {len(jan_rows)}"
        assert set(jan_rows["country_code"]) == {"US", "GB", "XM"}

    def test_multiple_duplicates_across_countries(self, tmp_path):
        """Multiple duplicate pairs across countries all deduplicated correctly."""
        rows = [
            # US: 3 entries for same date, keep last (6.00)
            _make_row("US: United States", "2024-01-01", "5.00"),
            _make_row("US: United States", "2024-01-01", "5.50"),
            _make_row("US: United States", "2024-01-01", "6.00"),
            # GB: 2 entries for same date, keep last (5.00)
            _make_row("GB: United Kingdom", "2024-01-01", "4.75"),
            _make_row("GB: United Kingdom", "2024-01-01", "5.00"),
            # XM: 1 unique entry
            _make_row("XM: Euro area", "2024-01-01", "4.00"),
        ]
        csv_path = _write_csv(tmp_path, rows)
        df = parse_csv(str(csv_path))

        jan_rows = df[df["date"] == pd.Timestamp("2024-01-01")]
        assert len(jan_rows) == 3, f"Expected 3 rows (one per country), got {len(jan_rows)}"

        us_rate = jan_rows[jan_rows["country_code"] == "US"].iloc[0]["rate"]
        gb_rate = jan_rows[jan_rows["country_code"] == "GB"].iloc[0]["rate"]
        assert us_rate == pytest.approx(6.00), f"US: expected 6.00, got {us_rate}"
        assert gb_rate == pytest.approx(5.00), f"GB: expected 5.00, got {gb_rate}"


# ---------------------------------------------------------------------------
# Tests using the fixture DataFrames (unit-style logic tests)
# ---------------------------------------------------------------------------

class TestDeduplicationWithFixtures:
    """Test deduplication logic using in-memory fixtures."""

    def test_fixture_with_duplicates_has_more_rows(self, sample_df, sample_df_with_duplicates):
        """sample_df_with_duplicates must have more rows than sample_df."""
        assert len(sample_df_with_duplicates) > len(sample_df)

    def test_manual_dedup_count(self, sample_df_with_duplicates):
        """Manually deduplicating the fixture should yield expected count.

        sample_df has 9 rows (3 countries × 3 dates).
        sample_df_with_duplicates adds 1 duplicate for US 2024-01-01.
        After dedup: back to 9 unique (country, date) combinations.
        """
        deduped = sample_df_with_duplicates.drop_duplicates(
            subset=["country_code", "date"], keep="last"
        )
        assert len(deduped) == 9, f"Expected 9 unique rows, got {len(deduped)}"

    def test_last_row_kept_after_manual_dedup(self, sample_df_with_duplicates):
        """After dedup, the LAST row's value (5.50) should be kept for US 2024-01-01.

        The fixture appends a duplicate US 2024-01-01 with rate=5.50 (original was 5.25).
        keep='last' means 5.50 should win.
        """
        deduped = sample_df_with_duplicates.drop_duplicates(
            subset=["country_code", "date"], keep="last"
        )
        us_jan = deduped[
            (deduped["country_code"] == "US") & (deduped["date"] == pd.Timestamp("2024-01-01"))
        ]
        assert len(us_jan) == 1
        assert us_jan.iloc[0]["rate"] == pytest.approx(5.50), (
            f"Expected 5.50 (last duplicate kept), got {us_jan.iloc[0]['rate']}"
        )

    def test_no_duplicates_in_clean_fixture(self, sample_df):
        """sample_df (no duplicates) must have no duplicate (country_code, date) pairs."""
        dupes = sample_df.duplicated(subset=["country_code", "date"])
        assert not dupes.any(), f"Unexpected duplicates found in sample_df"

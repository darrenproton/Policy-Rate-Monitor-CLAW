"""
parser.py — Parse and tidy the BIS central bank policy rate flat CSV.

Responsibilities:
- Read the raw CSV (which has "CODE: Label" compound columns)
- Split REF_AREA into country_code / country_name
- Parse TIME_PERIOD as datetime
- Coerce OBS_VALUE to float (NaN for empty/missing)
- Rename / drop columns into a clean schema, retaining ALL metadata
- Deduplicate on (country_code, date), keeping last occurrence
- Sort by (country_code, date)
"""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)

# Raw CSV column name → clean internal name
_COLUMN_MAP = {
    "FREQ:Frequency":                                       "freq_raw",
    "REF_AREA:Reference area":                              "ref_area_raw",
    "TIME_PERIOD:Time period or range":                     "date",
    "OBS_VALUE:Observation Value":                          "rate",
    "UNIT_MEASURE:Unit of measure":                         "unit_measure",
    "UNIT_MULT:Unit Multiplier":                            "unit_mult",
    "TIME_FORMAT:Time Format":                              "time_format",
    "COMPILATION:Compilation":                              "compilation",
    "DECIMALS:Decimals":                                    "decimals",
    "SOURCE_REF:Publication Source":                        "source_ref",
    "SUPP_INFO_BREAKS:Supplemental information and breaks": "supp_info_breaks",
    "TITLE:Title":                                          "title",
    "OBS_STATUS:Observation Status":                        "obs_status",
    "OBS_CONF:Observation confidentiality":                 "obs_conf",
    "OBS_PRE_BREAK:Pre-Break Observation":                  "obs_pre_break",
}

# Final column order — these will be present in the returned DataFrame
_OUTPUT_COLS = [
    # Identifiers
    "country_code",
    "country_name",
    "date",
    "rate",
    # Frequency metadata
    "freq_code",
    "freq_label",
    # Unit metadata
    "unit_measure",
    "unit_mult",
    "decimals",
    # Textual metadata
    "compilation",
    "source_ref",
    "title",
    "supp_info_breaks",
    # Observation status
    "obs_status",
    "obs_conf",
    "obs_pre_break",
    # Other
    "time_format",
]


def _split_code_label(series: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Split a 'CODE: Label' series into two separate series (code, label).

    Handles the BIS convention where fields look like ``'SA: Saudi Arabia'``.
    If the value does not contain ``': '``, the whole string is used as the
    code and the label is set to the same value.

    Parameters
    ----------
    series:
        String Series with values in the form ``'CODE: Label'``.

    Returns
    -------
    tuple[pd.Series, pd.Series]
        ``(codes, labels)`` both with the same index as *series*.
    """
    split = series.str.split(": ", n=1, expand=True)
    codes = split[0].str.strip()
    labels = split[1].str.strip() if 1 in split.columns else codes.copy()
    # Fill NaN labels with the code (handles values without ': ')
    labels = labels.fillna(codes)
    return codes, labels


def parse_csv(csv_path: str | Path) -> pd.DataFrame:
    """Parse the BIS flat CSV and return a tidy DataFrame.

    The BIS ``WS_CBPOL_csv_flat.csv`` file uses a compound ``CODE: Label``
    format for categorical columns and includes commas inside quoted fields
    (e.g. in ``COMPILATION``).  This function:

    * Uses the Python CSV engine to handle embedded commas in quoted fields.
    * Splits ``REF_AREA`` into ``country_code`` / ``country_name``.
    * Splits ``FREQ`` into ``freq_code`` / ``freq_label``.
    * Parses ``TIME_PERIOD`` as :class:`~pandas.Timestamp`.
    * Coerces ``OBS_VALUE`` to ``float64`` (empty/missing → ``NaN``).
    * Retains **all** metadata columns.
    * Deduplicates on ``(country_code, date)``, keeping the **last** row.
    * Sorts by ``(country_code, date)``.

    Parameters
    ----------
    csv_path:
        Path to the extracted ``WS_CBPOL_csv_flat.csv`` file.

    Returns
    -------
    pd.DataFrame
        Columns: ``country_code``, ``country_name``, ``date``, ``rate``,
        ``freq_code``, ``freq_label``, ``unit_measure``, ``unit_mult``,
        ``decimals``, ``compilation``, ``source_ref``, ``title``,
        ``supp_info_breaks``, ``obs_status``, ``obs_conf``, ``obs_pre_break``,
        ``time_format``.
    """
    csv_path = Path(csv_path)
    logger.info("Parsing CSV: %s", csv_path)

    # Python engine handles quoted fields containing commas (e.g. COMPILATION).
    df = pd.read_csv(
        csv_path,
        engine="python",
        dtype=str,
        na_values=[""],
        keep_default_na=False,
    )
    logger.info("Raw shape: %s", df.shape)

    # Keep only recognised columns and rename
    keep_cols = [c for c in df.columns if c in _COLUMN_MAP]
    df = df[keep_cols].rename(columns=_COLUMN_MAP)

    # --- REF_AREA: "SA: Saudi Arabia" → country_code, country_name ---
    if "ref_area_raw" in df.columns:
        df["country_code"], df["country_name"] = _split_code_label(
            df["ref_area_raw"].fillna("")
        )
        df = df.drop(columns=["ref_area_raw"])

    # --- FREQ: "D: Daily" → freq_code, freq_label ---
    if "freq_raw" in df.columns:
        df["freq_code"], df["freq_label"] = _split_code_label(
            df["freq_raw"].fillna("")
        )
        df = df.drop(columns=["freq_raw"])

    # --- date: parse TIME_PERIOD as datetime ---
    df["date"] = pd.to_datetime(df["date"], errors="coerce")

    # --- rate: coerce OBS_VALUE to float ---
    df["rate"] = pd.to_numeric(df["rate"], errors="coerce")

    # --- Strip whitespace from all remaining string columns ---
    for col in df.select_dtypes(include="object").columns:
        df[col] = df[col].fillna("").str.strip()

    # --- Drop rows where date could not be parsed (no meaningful observation) ---
    nat_count = df["date"].isna().sum()
    if nat_count:
        logger.info("Dropping %d rows with unparseable dates", nat_count)
        df = df.dropna(subset=["date"])

    # --- Deduplicate on (country_code, date), keep last occurrence ---
    before = len(df)
    df = df.drop_duplicates(subset=["country_code", "date"], keep="last")
    after = len(df)
    if before != after:
        logger.info("Deduplicated %d → %d rows", before, after)

    # --- Sort ---
    df = df.sort_values(["country_code", "date"]).reset_index(drop=True)

    # --- Final column order (only include columns that exist) ---
    output_cols = [c for c in _OUTPUT_COLS if c in df.columns]
    df = df[output_cols]

    logger.info(
        "Parsed %d observations across %d countries  (%s – %s)",
        len(df),
        df["country_code"].nunique(),
        df["date"].min().date(),
        df["date"].max().date(),
    )
    return df

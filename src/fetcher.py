"""
fetcher.py — Download and cache BIS central bank policy rate data.

The BIS publishes a bulk ZIP containing a flat CSV with daily policy rates
for ~50 central banks.  This module handles downloading, caching, and
extracting that file so the rest of the pipeline always has a fresh copy
without hammering the BIS server on every run.
"""

from __future__ import annotations

import logging
import os
import time
import zipfile
from pathlib import Path

import requests

logger = logging.getLogger(__name__)

BIS_ZIP_URL = "https://data.bis.org/static/bulk/WS_CBPOL_csv_flat.zip"
ZIP_FILENAME = "WS_CBPOL_csv_flat.zip"
CSV_FILENAME = "WS_CBPOL_csv_flat.csv"
CACHE_MAX_AGE_SECONDS = 24 * 60 * 60  # 24 hours


def _zip_is_fresh(zip_path: Path) -> bool:
    """Return True if *zip_path* exists and was modified less than 24 h ago."""
    if not zip_path.exists():
        return False
    age = time.time() - zip_path.stat().st_mtime
    return age < CACHE_MAX_AGE_SECONDS


def fetch_data(cache_dir: str = "data") -> Path:
    """Download (or use cached) BIS policy rate data and return the CSV path.

    Parameters
    ----------
    cache_dir:
        Directory where the ZIP and extracted CSV are stored.  Created
        automatically if it does not exist.

    Returns
    -------
    Path
        Absolute path to the extracted CSV file.

    Raises
    ------
    requests.HTTPError
        If the BIS server returns a non-2xx response.
    """
    cache_path = Path(cache_dir)
    cache_path.mkdir(parents=True, exist_ok=True)

    zip_path = cache_path / ZIP_FILENAME
    csv_path = cache_path / CSV_FILENAME

    if _zip_is_fresh(zip_path):
        logger.info("Cache hit — ZIP is less than 24 h old: %s", zip_path)
    else:
        logger.info("Downloading BIS data from %s …", BIS_ZIP_URL)
        response = requests.get(BIS_ZIP_URL, stream=True, timeout=60)
        response.raise_for_status()

        with open(zip_path, "wb") as fh:
            for chunk in response.iter_content(chunk_size=1024 * 256):
                fh.write(chunk)

        logger.info("Download complete — saved to %s", zip_path)

    # Always (re-)extract so the CSV is in sync with the ZIP on disk.
    logger.info("Extracting CSV from %s …", zip_path)
    with zipfile.ZipFile(zip_path) as zf:
        # The ZIP should contain exactly one CSV; find it defensively.
        csv_members = [m for m in zf.namelist() if m.endswith(".csv")]
        if not csv_members:
            raise FileNotFoundError(f"No CSV found inside {zip_path}")

        # Extract by member name but place it in cache_dir with our fixed name.
        member = csv_members[0]
        source = zf.open(member)
        with open(csv_path, "wb") as dest:
            dest.write(source.read())

    logger.info("CSV ready at %s", csv_path)
    return csv_path.resolve()

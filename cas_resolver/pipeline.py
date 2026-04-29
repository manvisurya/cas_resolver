"""Pipeline: read CSVs of chemical names, resolve to CAS, write enriched CSVs."""



from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd
import requests

from cas_resolver.pubchem import Resolution, resolve

logger = logging.getLogger(__name__)


def _process_file(
    path: Path,
    output_dir: Path,
    cache: dict[str, Resolution],
    session: requests.Session,
) -> None:
    """Resolve every name in one CSV; write enriched CSV to output_dir."""
    logger.info("Processing %s", path.name)

    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    if df.empty:
        logger.warning("Input file %s is empty; skipping.", path.name)
        return

    name_col = df.columns[0]

    resolutions: list[Resolution] = []
    for name in df[name_col]:
        if name not in cache:
            cache[name] = resolve(name, session=session)
        resolutions.append(cache[name])

    df["cas"] = [r.cas or "" for r in resolutions]
    df["status"] = [r.status for r in resolutions]

    output_path = output_dir / path.name
    df.to_csv(output_path, index=False)
    logger.info("Wrote %s (%d rows)", output_path, len(df))


def process_directory(input_dir: Path, output_dir: Path) -> None:
    """Resolve every CSV in input_dir; write same-named files to output_dir."""
    if not input_dir.exists():
        raise FileNotFoundError(f"Input directory does not exist: {input_dir}")

    output_dir.mkdir(parents=True, exist_ok=True)
    logger.info("Output directory ready: %s", output_dir.resolve())

    csv_paths = sorted(input_dir.glob("*.csv"))
    if not csv_paths:
        logger.warning(
            "No *.csv files found in %s — nothing to do.", input_dir.resolve()
        )
        return

    logger.info("Found %d input file(s) in %s", len(csv_paths), input_dir.resolve())

    cache: dict[str, Resolution] = {}
    with requests.Session() as session:
        for csv_path in csv_paths:
            _process_file(csv_path, output_dir, cache, session)
"""CLI entry: python -m cas_resolver."""
from __future__ import annotations

import argparse
import logging
from pathlib import Path

from cas_resolver.pipeline import process_directory


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Resolve chemical names in CSVs to CAS Registry Numbers."
    )
    parser.add_argument("--input-dir", type=Path, default=Path("data/input"))
    parser.add_argument("--output-dir", type=Path, default=Path("data/output"))
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=args.log_level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    process_directory(args.input_dir, args.output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
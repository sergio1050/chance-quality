"""Build the shot-quality analysis from StatsBomb open data.

Download the allowlist, build the DuckDB marts, fit the models, and write
web/data/analysis.json plus web/data/matches.json. Raw event JSON is not
part of the export.
"""

from __future__ import annotations

import argparse
import logging

from pipeline.download import prepare_raw
from pipeline.run import run


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-download", action="store_true", help="Use data/raw already on disk.")
    parser.add_argument("--download-only", action="store_true", help="Download the allowlist and stop.")
    parser.add_argument("--force-ingest", action="store_true", help="Rebuild the interim parquet.")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if args.download_only:
        prepare_raw(skip_download=False)
        return
    run(skip_download=args.skip_download, force_ingest=args.force_ingest)


if __name__ == "__main__":
    main()

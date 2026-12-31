"""Create the baseline schema if needed and apply pending SQL migrations."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.config import Settings
from pipeline.migrations import initialize_database


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database",
        help="Optional database name override instead of DB_NAME from .env",
    )
    args = parser.parse_args(argv)

    settings = Settings.from_env()
    result = initialize_database(settings, database=args.database)
    if result["baseline_created"]:
        print("Created baseline schema from db/init.sql.")
    applied = result["applied_migrations"]
    if applied:
        print("Applied migrations: " + ", ".join(applied))
    else:
        print("No pending migrations.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

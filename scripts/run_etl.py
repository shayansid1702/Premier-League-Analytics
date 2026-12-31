"""Initialize the schema if needed and run every ETL pipeline once.

Used as the scheduled job command on Railway (and handy for a manual refresh).
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.cli import main as cli_main
from pipeline.config import Settings
from pipeline.migrations import initialize_database


def main() -> int:
    settings = Settings.from_env()
    result = initialize_database(settings)
    if result["baseline_created"]:
        print("Created baseline schema from db/init.sql.", flush=True)
    applied = result["applied_migrations"]
    if applied:
        print("Applied migrations: " + ", ".join(applied), flush=True)
    return cli_main(["run", "all"])


if __name__ == "__main__":
    raise SystemExit(main())

"""Extract standings from Premierlytics into a run-scoped Bronze artifact.

Use ``--season-id`` to load a specific competition season (for example a
historical season). Standings rows are stored under the composite key
``(team_id, competition_season_id)``, so loading another season never
overwrites earlier seasons.
"""

from __future__ import annotations

import argparse

from pipeline.config import Settings
from pipeline.runner import run_extract


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--season-id",
        help="Competition season ID to extract; defaults to SEASON_ID from the environment.",
    )
    args = parser.parse_args(argv)

    overrides = {"season_id": args.season_id} if args.season_id else {}
    settings = Settings.from_env(**overrides)
    manifest = run_extract("standings", settings)
    print(
        f"Extracted {manifest['record_count']} standings rows for season "
        f"{manifest['season_id']} -> {manifest['bronze_path']} "
        f"(run {manifest['run_id']})"
    )


if __name__ == "__main__":
    main()

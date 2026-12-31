"""Command line entry points for migrations and full pipeline runs."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from pipeline.config import Settings
from pipeline.migrations import initialize_database
from pipeline.runner import run_pipeline
from pipeline.tables import PIPELINE_SPECS

PIPELINES = tuple(PIPELINE_SPECS)


def _settings_from_args(args: argparse.Namespace) -> Settings:
    overrides: dict[str, object] = {}
    if getattr(args, "data_dir", None):
        overrides["data_dir"] = Path(args.data_dir)
    if getattr(args, "season_id", None):
        overrides["season_id"] = args.season_id
    return Settings.from_env(**overrides)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m pipeline.cli",
        description="Premier League Analytics incremental pipeline tools",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    migrate = subparsers.add_parser("migrate", help="Apply pending SQL migrations")
    migrate.add_argument(
        "--database",
        help="Optional target database name override (for isolated test databases)",
    )

    run = subparsers.add_parser("run", help="Run extract, transform and load")
    run.add_argument("pipeline", choices=(*PIPELINES, "all"))
    run.add_argument("--data-dir", help="Override the pipeline data directory")
    run.add_argument("--season-id", help="Override SEASON_ID for extraction")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    settings = _settings_from_args(args)

    if args.command == "migrate":
        result = initialize_database(settings, database=args.database)
        if result["baseline_created"]:
            print("Created baseline schema from db/init.sql.")
        applied = result["applied_migrations"]
        if applied:
            print("Applied migrations: " + ", ".join(applied))
        else:
            print("No pending migrations.")
        return 0

    if args.command == "run":
        targets = list(PIPELINES) if args.pipeline == "all" else [args.pipeline]
        for pipeline in targets:
            manifest = run_pipeline(pipeline, settings)
            summary = {
                "pipeline": pipeline,
                "run_id": manifest["run_id"],
                "records": manifest["transformed_count"],
                "duplicates_skipped": manifest["duplicate_rows_skipped"],
                "load": manifest["load"],
                "validation": manifest.get("validation"),
                "watermark_utc": manifest["watermark_utc"],
            }
            print(json.dumps(summary, indent=2))
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())

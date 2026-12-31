"""Incrementally upsert transformed standings and advance the watermark.

Rows are upserted on ``(team_id, competition_season_id)``; a new season inserts
new rows and existing seasons are never overwritten by other seasons.
"""

from pipeline.runner import run_load


def main() -> None:
    manifest = run_load("standings")
    load = manifest["load"]
    validation = manifest.get("validation") or {}
    print(
        "Standings load complete: "
        f"inserted={load['inserted']}, updated={load['updated']}, "
        f"unchanged={load['unchanged']}"
    )
    print(
        "Validation: "
        f"accepted={validation.get('accepted_count', 0)}, "
        f"rejected={validation.get('rejected_count', 0)}, "
        f"warnings={validation.get('warning_count', 0)}"
    )
    print(f"Watermark: {manifest['watermark_utc']} (run {manifest['run_id']})")


if __name__ == "__main__":
    main()

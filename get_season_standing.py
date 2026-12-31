"""Extract standings from Premierlytics into a run-scoped Bronze artifact."""

from pipeline.runner import run_extract


def main() -> None:
    manifest = run_extract("standings")
    print(
        f"Extracted {manifest['record_count']} standings rows -> "
        f"{manifest['bronze_path']} (run {manifest['run_id']})"
    )


if __name__ == "__main__":
    main()

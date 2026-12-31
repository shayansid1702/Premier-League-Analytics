"""Extract fixtures from Premierlytics into a run-scoped Bronze artifact."""

from pipeline.runner import run_extract


def main() -> None:
    manifest = run_extract("fixtures")
    print(
        f"Extracted {manifest['record_count']} fixtures -> "
        f"{manifest['bronze_path']} (run {manifest['run_id']})"
    )


if __name__ == "__main__":
    main()

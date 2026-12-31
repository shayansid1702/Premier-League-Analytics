"""Extract player statistics from Premierlytics into Bronze."""

from pipeline.runner import run_extract


def main() -> None:
    manifest = run_extract("players")
    print(
        f"Extracted {manifest['record_count']} player stat rows -> "
        f"{manifest['bronze_path']} (run {manifest['run_id']})"
    )


if __name__ == "__main__":
    main()

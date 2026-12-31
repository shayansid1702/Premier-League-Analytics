"""Transform the latest extracted player statistics artifact into Silver."""

from pipeline.runner import run_transform


def main() -> None:
    manifest = run_transform("players")
    print(
        f"Transformed {manifest['transformed_count']} player rows -> "
        f"{manifest['silver_path']} (run {manifest['run_id']}) "
        f"(duplicates skipped: {manifest['duplicate_rows_skipped']})"
    )


if __name__ == "__main__":
    main()

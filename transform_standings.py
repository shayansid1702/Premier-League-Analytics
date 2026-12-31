"""Transform the latest extracted standings artifact into Silver."""

from pipeline.runner import run_transform


def main() -> None:
    manifest = run_transform("standings")
    print(
        f"Transformed {manifest['transformed_count']} standings rows -> "
        f"{manifest['silver_path']} (run {manifest['run_id']})"
    )


if __name__ == "__main__":
    main()

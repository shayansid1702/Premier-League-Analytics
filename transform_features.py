"""Transform the latest extracted fixtures artifact into Silver."""

from pipeline.runner import run_transform


def main() -> None:
    manifest = run_transform("fixtures")
    print(
        f"Transformed {manifest['transformed_count']} fixtures -> "
        f"{manifest['silver_path']} (run {manifest['run_id']})"
    )


if __name__ == "__main__":
    main()

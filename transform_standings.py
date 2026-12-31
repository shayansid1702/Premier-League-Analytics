"""Transform the latest extracted standings artifact into Silver.

The competition season ID and season label are carried from the API payload
into every transformed row so the composite standings key is season-aware.
"""

from pipeline.runner import run_transform


def main() -> None:
    manifest = run_transform("standings")
    print(
        f"Transformed {manifest['transformed_count']} standings rows for season "
        f"{manifest['season_id']} -> {manifest['silver_path']} "
        f"(run {manifest['run_id']})"
    )


if __name__ == "__main__":
    main()

"""Extract fixtures from Premierlytics into a run-scoped Bronze artifact.

Pagination is validated while following cursors. A missing, malformed or
repeated cursor raises ``ApiError`` before any Bronze artifact or latest
pointer is written, so the process exits non-zero and Airflow retries the task.
"""

from pipeline.runner import run_extract


def main() -> None:
    manifest = run_extract("fixtures")
    print(
        f"Extracted {manifest['record_count']} fixtures -> "
        f"{manifest['bronze_path']} (run {manifest['run_id']})"
    )


if __name__ == "__main__":
    main()

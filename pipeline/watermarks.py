"""Watermark reads and transactional advances for each pipeline."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from pipeline.tables import parse_utc_datetime


@dataclass(frozen=True)
class Watermark:
    pipeline_name: str
    watermark_utc: datetime
    last_run_id: str
    source_as_of: datetime | None
    updated_at: datetime | None


def get_watermark(cursor, pipeline_name: str) -> Watermark | None:
    cursor.execute(
        """
        SELECT pipeline_name, watermark_utc, last_run_id, source_as_of, updated_at
        FROM etl_watermarks
        WHERE pipeline_name = %s
        """,
        (pipeline_name,),
    )
    row = cursor.fetchone()
    if not row:
        return None
    return Watermark(
        pipeline_name=row["pipeline_name"],
        watermark_utc=parse_utc_datetime(row["watermark_utc"]),
        last_run_id=row["last_run_id"],
        source_as_of=parse_utc_datetime(row["source_as_of"]),
        updated_at=parse_utc_datetime(row["updated_at"]),
    )


def advance_watermark(
    cursor,
    pipeline_name: str,
    watermark_utc: datetime,
    run_id: str,
    source_as_of: datetime | None = None,
) -> None:
    """Advance a pipeline watermark inside the caller's load transaction.

    Call this only after all data upserts for the run have succeeded and before
    the transaction commits. If the transaction rolls back, this update rolls
    back with it. Watermarks are monotonic: a delayed run cannot move a
    watermark backwards.
    """
    normalized_watermark = parse_utc_datetime(watermark_utc)
    normalized_source_as_of = parse_utc_datetime(source_as_of)
    cursor.execute(
        """
        INSERT INTO etl_watermarks (
            pipeline_name, watermark_utc, last_run_id, source_as_of
        )
        VALUES (%s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE
            watermark_utc = GREATEST(watermark_utc, VALUES(watermark_utc)),
            last_run_id = VALUES(last_run_id),
            source_as_of = COALESCE(VALUES(source_as_of), source_as_of),
            updated_at = CURRENT_TIMESTAMP
        """,
        (pipeline_name, normalized_watermark, run_id, normalized_source_as_of),
    )

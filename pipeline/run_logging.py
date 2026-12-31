"""MySQL persistence for ETL run status and data-quality validation results."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Iterable

from pipeline.config import Settings
from pipeline.db import db_transaction
from pipeline.tables import parse_utc_datetime
from pipeline.validation import ValidationIssue, to_jsonable


def _utc_now() -> datetime:
    return parse_utc_datetime(datetime.now(timezone.utc))


def _timestamp(value: datetime | str | None) -> datetime:
    parsed = parse_utc_datetime(value)
    return parsed or _utc_now()


def start_run(
    settings: Settings,
    run_id: str,
    pipeline: str,
    *,
    started_at: datetime | str | None = None,
    stage: str,
) -> None:
    """Create or reopen the run-log row for a pipeline run at a stage."""
    started = _timestamp(started_at)
    with db_transaction(settings) as (_, cursor):
        cursor.execute(
            """
            INSERT INTO etl_run_logs (
                run_id, pipeline_name, status, current_stage, started_at
            )
            VALUES (%s, %s, 'running', %s, %s)
            ON DUPLICATE KEY UPDATE
                pipeline_name = VALUES(pipeline_name),
                status = 'running',
                current_stage = VALUES(current_stage),
                started_at = COALESCE(started_at, VALUES(started_at)),
                finished_at = NULL,
                error_message = NULL
            """,
            (run_id, pipeline, stage, started),
        )


def update_run_stage(
    settings: Settings,
    run_id: str,
    *,
    stage: str | None = None,
    extracted_count: int | None = None,
    transformed_count: int | None = None,
) -> None:
    with db_transaction(settings) as (_, cursor):
        cursor.execute(
            """
            UPDATE etl_run_logs
            SET
                current_stage = COALESCE(%s, current_stage),
                extracted_count = COALESCE(%s, extracted_count),
                transformed_count = COALESCE(%s, transformed_count)
            WHERE run_id = %s
            """,
            (stage, extracted_count, transformed_count, run_id),
        )


def record_quality_issues(
    settings: Settings,
    run_id: str,
    pipeline: str,
    issues: Iterable[ValidationIssue],
) -> None:
    """Replace stored validation results for a run in a dedicated transaction."""
    issue_list = list(issues)
    with db_transaction(settings) as (_, cursor):
        cursor.execute(
            "DELETE FROM data_quality_logs WHERE run_id = %s",
            (run_id,),
        )
        for issue in issue_list:
            raw_payload = None
            if issue.raw_payload is not None:
                raw_payload = json.dumps(
                    to_jsonable(issue.raw_payload),
                    ensure_ascii=False,
                    sort_keys=True,
                )
            cursor.execute(
                """
                INSERT INTO data_quality_logs (
                    run_id, pipeline_name, target_table, record_key,
                    rule_name, severity, outcome, message, raw_payload
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    run_id,
                    pipeline[:50],
                    (issue.target_table or pipeline)[:100],
                    issue.record_key[:255] if issue.record_key else None,
                    issue.rule_name[:100],
                    issue.severity[:20],
                    issue.outcome[:20],
                    issue.message,
                    raw_payload,
                ),
            )


def complete_run_success(
    cursor,
    run_id: str,
    pipeline: str,
    *,
    stats: Any,
    summary: dict[str, Any],
    started_at: datetime | str | None = None,
    finished_at: datetime | str | None = None,
) -> None:
    """Mark a load successful inside the caller's data transaction."""
    finished = _timestamp(finished_at)
    cursor.execute(
        """
        UPDATE etl_run_logs
        SET
            status = 'success',
            current_stage = 'load',
            finished_at = %s,
            accepted_count = %s,
            rejected_count = %s,
            critical_count = %s,
            warning_count = %s,
            inserted_count = %s,
            updated_count = %s,
            unchanged_count = %s,
            error_message = NULL
        WHERE run_id = %s
        """,
        (
            finished,
            int(summary.get("accepted_count", 0)),
            int(summary.get("rejected_count", 0)),
            int(summary.get("critical_count", 0)),
            int(summary.get("warning_count", 0)),
            int(stats.inserted),
            int(stats.updated),
            int(stats.unchanged),
            run_id,
        ),
    )
    if cursor.rowcount == 0:
        started = _timestamp(started_at)
        cursor.execute(
            """
            INSERT INTO etl_run_logs (
                run_id, pipeline_name, status, current_stage, started_at,
                finished_at, accepted_count, rejected_count, critical_count,
                warning_count, inserted_count, updated_count, unchanged_count
            )
            VALUES (
                %s, %s, 'success', 'load', %s, %s, %s, %s, %s, %s, %s, %s, %s
            )
            """,
            (
                run_id,
                pipeline[:50],
                started,
                finished,
                int(summary.get("accepted_count", 0)),
                int(summary.get("rejected_count", 0)),
                int(summary.get("critical_count", 0)),
                int(summary.get("warning_count", 0)),
                int(stats.inserted),
                int(stats.updated),
                int(stats.unchanged),
            ),
        )


def mark_run_failed(
    settings: Settings,
    run_id: str,
    pipeline: str,
    error_message: str,
    *,
    stage: str | None = None,
    summary: dict[str, Any] | None = None,
    started_at: datetime | str | None = None,
) -> None:
    """Record a failed run status even when the data load rolled back."""
    now = _utc_now()
    started = _timestamp(started_at)
    summary = summary or {}
    message = (error_message or "Pipeline run failed")[:8000]
    with db_transaction(settings) as (_, cursor):
        cursor.execute(
            """
            INSERT INTO etl_run_logs (
                run_id, pipeline_name, status, current_stage, started_at,
                finished_at, accepted_count, rejected_count, critical_count,
                warning_count, error_message
            )
            VALUES (%s, %s, 'failed', %s, %s, %s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                pipeline_name = VALUES(pipeline_name),
                status = 'failed',
                current_stage = COALESCE(VALUES(current_stage), current_stage),
                finished_at = VALUES(finished_at),
                accepted_count = VALUES(accepted_count),
                rejected_count = VALUES(rejected_count),
                critical_count = GREATEST(critical_count, VALUES(critical_count)),
                warning_count = GREATEST(warning_count, VALUES(warning_count)),
                error_message = VALUES(error_message)
            """,
            (
                run_id,
                pipeline[:50],
                stage,
                started,
                now,
                int(summary.get("accepted_count", 0)),
                int(summary.get("rejected_count", 0)),
                int(summary.get("critical_count", 0)),
                int(summary.get("warning_count", 0)),
                message,
            ),
        )

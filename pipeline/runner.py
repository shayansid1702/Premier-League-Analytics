"""Orchestration for extract -> transform -> validated incremental load stages."""

from __future__ import annotations

from contextlib import suppress
from datetime import datetime
from typing import Any

from pipeline import (
    artifacts,
    extractors,
    loaders,
    run_logging,
    transformers,
    validation,
)
from pipeline.api_client import ApiError, PremierlyticsClient
from pipeline.config import Settings
from pipeline.tables import PIPELINE_SPECS
from pipeline.validation import ValidationError, make_failure_issue


def build_client(settings: Settings) -> PremierlyticsClient:
    return PremierlyticsClient(
        api_key=settings.api_key,
        base_url=settings.api_base_url,
        timeout=settings.request_timeout,
        max_retries=settings.max_retries,
    )


def _source_as_of(pipeline: str, payload: dict[str, Any]) -> datetime | None:
    meta = payload.get("meta") if isinstance(payload.get("meta"), dict) else {}
    value = meta.get("data_as_of") or meta.get("as_of")
    if not value and pipeline == "standings":
        data = payload.get("data")
        if isinstance(data, dict):
            value = data.get("as_of")
    return artifacts.parse_iso(value if isinstance(value, str) else None)


def _safe_mark_failed(
    settings: Settings,
    run_id: str,
    pipeline: str,
    error: BaseException | str,
    *,
    stage: str,
    summary: dict[str, Any] | None = None,
    started_at: object = None,
) -> None:
    with suppress(Exception):
        run_logging.mark_run_failed(
            settings,
            run_id,
            pipeline,
            str(error),
            stage=stage,
            summary=summary,
            started_at=started_at,
        )


def _safe_record_issue(
    settings: Settings,
    run_id: str,
    pipeline: str,
    issue: validation.ValidationIssue,
) -> None:
    with suppress(Exception):
        run_logging.record_quality_issues(
            settings, run_id, pipeline, [issue]
        )


def extract_run(
    pipeline: str,
    settings: Settings,
    *,
    client=None,
    now: datetime | None = None,
) -> dict[str, Any]:
    if pipeline not in PIPELINE_SPECS:
        raise ValueError(f"Unknown pipeline: {pipeline}")

    moment = now or artifacts.utc_now()
    run_id = artifacts.new_run_id(pipeline, moment)
    run_logging.start_run(
        settings, run_id, pipeline, started_at=moment, stage="extract"
    )
    try:
        api_client = client or build_client(settings)
        payload = extractors.extract_payload(pipeline, api_client, settings)
        pagination = extractors.payload_pagination(pipeline, payload)
        if not pagination.get("complete"):
            raise ApiError(
                f"{pipeline.capitalize()} extraction pagination is incomplete "
                f"(has_more={pagination.get('has_more')!r}, "
                f"next_cursor={pagination.get('next_cursor')!r}); "
                "refusing to save a partial dataset"
            )
        bronze_path = artifacts.write_bronze(settings, pipeline, run_id, payload)

        manifest: dict[str, Any] = {
            "run_id": run_id,
            "pipeline": pipeline,
            "stage": "extracted",
            "season_id": settings.season_id,
            "extracted_at": artifacts.to_iso(moment),
            "source_as_of": artifacts.to_iso(_source_as_of(pipeline, payload)),
            "bronze_path": bronze_path,
            "record_count": extractors.payload_record_count(pipeline, payload),
            "pagination": pagination,
        }
        artifacts.save_manifest(settings, manifest)
        run_logging.update_run_stage(
            settings,
            run_id,
            stage="extract",
            extracted_count=manifest["record_count"],
        )
        return manifest
    except Exception as exc:
        _safe_mark_failed(
            settings,
            run_id,
            pipeline,
            exc,
            stage="extract",
            started_at=moment,
        )
        raise


def transform_run(manifest: dict[str, Any], settings: Settings) -> dict[str, Any]:
    pipeline = str(manifest["pipeline"])
    if pipeline not in PIPELINE_SPECS:
        raise ValueError(f"Unknown pipeline: {pipeline}")

    run_id = str(manifest["run_id"])
    run_logging.start_run(
        settings,
        run_id,
        pipeline,
        started_at=manifest.get("extracted_at"),
        stage="transform",
    )
    try:
        payload = artifacts.read_bronze(settings, str(manifest["bronze_path"]))
        if not isinstance(payload, dict):
            raise ValueError(
                f"Bronze payload for {run_id} is not an object"
            )
        result = transformers.transform_payload(pipeline, payload)
        silver_path = artifacts.write_silver(
            settings,
            pipeline,
            run_id,
            PIPELINE_SPECS[pipeline],
            result.rows,
        )

        updated = dict(manifest)
        updated.update(
            {
                "stage": "transformed",
                "transformed_at": artifacts.to_iso(artifacts.utc_now()),
                "silver_path": silver_path,
                "transformed_count": len(result.rows),
                "duplicate_rows_skipped": result.duplicate_rows_skipped,
            }
        )
        artifacts.save_manifest(settings, updated)
        run_logging.update_run_stage(
            settings,
            run_id,
            stage="transform",
            transformed_count=len(result.rows),
        )
        return updated
    except Exception as exc:
        _safe_record_issue(
            settings,
            run_id,
            pipeline,
            make_failure_issue(
                pipeline,
                "transform.failure",
                str(exc),
            ),
        )
        _safe_mark_failed(
            settings,
            run_id,
            pipeline,
            exc,
            stage="transform",
            started_at=manifest.get("extracted_at"),
        )
        raise


def load_run(manifest: dict[str, Any], settings: Settings) -> dict[str, Any]:
    pipeline = str(manifest["pipeline"])
    if pipeline not in PIPELINE_SPECS:
        raise ValueError(f"Unknown pipeline: {pipeline}")

    run_id = str(manifest["run_id"])
    run_logging.start_run(
        settings,
        run_id,
        pipeline,
        started_at=manifest.get("extracted_at"),
        stage="load",
    )
    try:
        rows = artifacts.read_silver(
            settings,
            str(manifest["silver_path"]),
            PIPELINE_SPECS[pipeline],
        )
        result = validation.validate_rows(
            pipeline,
            rows,
            pagination=manifest.get("pagination"),
        )
    except Exception as exc:
        _safe_record_issue(
            settings,
            run_id,
            pipeline,
            make_failure_issue(
                pipeline,
                "validation.execution_error",
                str(exc),
            ),
        )
        _safe_mark_failed(
            settings,
            run_id,
            pipeline,
            exc,
            stage="load",
            started_at=manifest.get("extracted_at"),
        )
        raise

    rejected_path: str | None = None
    try:
        if result.rejected_records:
            rejected_path = artifacts.write_rejected(
                settings,
                pipeline,
                run_id,
                [record.to_dict() for record in result.rejected_records],
            )
        # Validation logs commit independently so diagnostics remain available
        # even if the subsequent data load fails.
        run_logging.record_quality_issues(
            settings, run_id, pipeline, result.issues
        )
    except Exception as exc:
        _safe_mark_failed(
            settings,
            run_id,
            pipeline,
            exc,
            stage="load",
            summary=result.to_summary(),
            started_at=manifest.get("extracted_at"),
        )
        raise

    if result.has_fatal_errors:
        message = "; ".join(issue.message for issue in result.fatal_issues)
        _safe_mark_failed(
            settings,
            run_id,
            pipeline,
            message,
            stage="load",
            summary=result.to_summary(),
            started_at=manifest.get("extracted_at"),
        )
        raise ValidationError(message)

    try:
        stats = loaders.load_pipeline(
            manifest,
            settings,
            rows=result.accepted_rows,
            validation_summary=result.to_summary(),
        )
    except Exception as exc:
        _safe_mark_failed(
            settings,
            run_id,
            pipeline,
            exc,
            stage="load",
            summary=result.to_summary(),
            started_at=manifest.get("extracted_at"),
        )
        raise

    updated = dict(manifest)
    updated.update(
        {
            "stage": "loaded",
            "loaded_at": artifacts.to_iso(artifacts.utc_now()),
            "load": stats.to_dict(),
            "validation": {
                **result.to_summary(),
                "rejected_path": rejected_path,
            },
            "rejected_path": rejected_path,
            "watermark_utc": manifest["extracted_at"],
        }
    )
    # The database transaction already committed before the manifest is marked
    # loaded. A manifest failure here cannot roll back committed data; rerunning
    # the same transform/load is idempotent.
    artifacts.save_manifest(settings, updated)
    return updated


def run_extract(
    pipeline: str,
    settings: Settings | None = None,
    *,
    client=None,
    now: datetime | None = None,
) -> dict[str, Any]:
    resolved = settings or Settings.from_env()
    return extract_run(pipeline, resolved, client=client, now=now)


def run_transform(
    pipeline: str, settings: Settings | None = None
) -> dict[str, Any]:
    resolved = settings or Settings.from_env()
    manifest = artifacts.read_latest_manifest(resolved, pipeline, "extract")
    return transform_run(manifest, resolved)


def run_load(pipeline: str, settings: Settings | None = None) -> dict[str, Any]:
    resolved = settings or Settings.from_env()
    manifest = artifacts.read_latest_manifest(resolved, pipeline, "transform")
    return load_run(manifest, resolved)


def run_pipeline(
    pipeline: str,
    settings: Settings | None = None,
    *,
    client=None,
    now: datetime | None = None,
) -> dict[str, Any]:
    resolved = settings or Settings.from_env()
    extracted = extract_run(pipeline, resolved, client=client, now=now)
    transformed = transform_run(extracted, resolved)
    return load_run(transformed, resolved)

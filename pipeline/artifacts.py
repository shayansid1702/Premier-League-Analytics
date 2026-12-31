"""Run-scoped artifact and manifest handling.

Each extract writes an immutable run ID, its Bronze payload and a manifest.
Transform and load update that manifest and explicit "latest" pointers, so no
stage depends on filesystem modification times.
"""

from __future__ import annotations

import csv
import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

from pipeline.config import Settings
from pipeline.tables import TableSpec, parse_utc_datetime

STAGE_POINTERS = {
    "extracted": "extract",
    "transformed": "transform",
    "loaded": "load",
}

CANONICAL_SILVER_NAMES = {
    "standings": "standings_clean.csv",
    "fixtures": "fixtures_clean.csv",
    "players": "player_stats_clean.csv",
}


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def to_iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    normalized = value
    if normalized.tzinfo is None:
        normalized = normalized.replace(tzinfo=timezone.utc)
    else:
        normalized = normalized.astimezone(timezone.utc)
    return normalized.isoformat(timespec="microseconds").replace("+00:00", "Z")


def parse_iso(value: str | None) -> datetime | None:
    return parse_utc_datetime(value)


def new_run_id(pipeline: str, now: datetime | None = None) -> str:
    moment = now or utc_now()
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    stamp = moment.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    return f"{pipeline}_{stamp}_{uuid.uuid4().hex[:8]}"


def _atomic_write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        temp_path.write_text(content, encoding="utf-8", newline="")
        os.replace(temp_path, path)
    finally:
        if temp_path.exists():
            temp_path.unlink()


def write_json_atomic(path: Path, data: object) -> None:
    _atomic_write_text(path, json.dumps(data, indent=2, ensure_ascii=False))


def read_json(path: Path) -> object:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def resolve_path(settings: Settings, relative_path: str) -> Path:
    root = settings.data_dir.resolve()
    path = (root / relative_path).resolve()
    if not path.is_relative_to(root):
        raise ValueError(f"Artifact path escapes data directory: {relative_path}")
    return path


def _relative_to_data_dir(settings: Settings, path: Path) -> str:
    return path.resolve().relative_to(settings.data_dir.resolve()).as_posix()


def write_bronze(
    settings: Settings, pipeline: str, run_id: str, payload: object
) -> str:
    relative_path = f"bronze/{pipeline}_{run_id}.json"
    write_json_atomic(resolve_path(settings, relative_path), payload)
    return relative_path


def read_bronze(settings: Settings, relative_path: str) -> object:
    return read_json(resolve_path(settings, relative_path))


def write_silver(
    settings: Settings,
    pipeline: str,
    run_id: str,
    spec: TableSpec,
    rows: list[dict[str, object]],
) -> str:
    fieldnames = list(spec.column_names)

    # Use a small in-memory buffer so the exact same CSV is written to both the
    # immutable run artifact and the historical canonical filename.
    import io

    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=fieldnames, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow(spec.serialize_row(row))
    csv_content = output.getvalue()

    artifact_rel = f"silver/{pipeline}_{run_id}_clean.csv"
    _atomic_write_text(resolve_path(settings, artifact_rel), csv_content)

    canonical_name = CANONICAL_SILVER_NAMES[pipeline]
    _atomic_write_text(resolve_path(settings, f"silver/{canonical_name}"), csv_content)
    return artifact_rel


def read_silver(
    settings: Settings, relative_path: str, spec: TableSpec
) -> list[dict[str, object]]:
    path = resolve_path(settings, relative_path)
    if not path.exists():
        raise FileNotFoundError(f"Silver artifact not found: {relative_path}")
    rows: list[dict[str, object]] = []
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            return rows
        missing = [name for name in spec.column_names if name not in reader.fieldnames]
        if missing:
            raise ValueError(
                f"Silver artifact {relative_path} is missing column(s): {', '.join(missing)}"
            )
        for raw in reader:
            rows.append(spec.deserialize_row(raw))
    return rows


def write_rejected(
    settings: Settings, pipeline: str, run_id: str, payload: object
) -> str:
    relative_path = f"rejected/{pipeline}_{run_id}.json"
    write_json_atomic(resolve_path(settings, relative_path), payload)
    return relative_path


def manifest_relpath(run_id: str) -> str:
    return f"manifests/{run_id}.json"


def pointer_relpath(pipeline: str, stage: str) -> str:
    return f"manifests/latest_{pipeline}_{stage}.json"


def save_manifest(settings: Settings, manifest: dict[str, object]) -> None:
    run_id = str(manifest["run_id"])
    pipeline = str(manifest["pipeline"])
    stage = str(manifest["stage"])

    write_json_atomic(
        resolve_path(settings, manifest_relpath(run_id)),
        manifest,
    )

    pointer_stage = STAGE_POINTERS.get(stage)
    if pointer_stage:
        write_json_atomic(
            resolve_path(settings, pointer_relpath(pipeline, pointer_stage)),
            {
                "pipeline": pipeline,
                "run_id": run_id,
                "manifest": manifest_relpath(run_id),
            },
        )


def load_manifest(settings: Settings, relative_path: str) -> dict[str, object]:
    data = read_json(resolve_path(settings, relative_path))
    if not isinstance(data, dict):
        raise ValueError(f"Invalid manifest at {relative_path}")
    return data


def read_latest_manifest(
    settings: Settings, pipeline: str, stage: str
) -> dict[str, object]:
    pointer_path = resolve_path(settings, pointer_relpath(pipeline, stage))
    if not pointer_path.exists():
        raise FileNotFoundError(
            f"No {stage} artifact pointer found for {pipeline}. "
            f"Run the earlier pipeline stage first."
        )
    pointer = read_json(pointer_path)
    if not isinstance(pointer, dict) or "manifest" not in pointer:
        raise ValueError(f"Invalid {stage} pointer for {pipeline}: {pointer_path}")
    return load_manifest(settings, str(pointer["manifest"]))

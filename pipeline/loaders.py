"""Incremental, transactional MySQL loaders.

Only rows whose values differ from the current database row are upserted.
Rows absent from a source snapshot are never deleted, preserving history.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pipeline import artifacts, run_logging
from pipeline.config import Settings
from pipeline.db import db_transaction
from pipeline.tables import (
    FIXTURES,
    PIPELINE_SPECS,
    PLAYER_BUNDLE,
    PLAYERS,
    PLAYER_STATS,
    STANDINGS,
    TableSpec,
)
from pipeline.watermarks import advance_watermark


@dataclass(frozen=True)
class TableLoadStats:
    table: str
    inserted: int
    updated: int
    unchanged: int


@dataclass(frozen=True)
class LoadStats:
    tables: tuple[TableLoadStats, ...]

    @property
    def inserted(self) -> int:
        return sum(table.inserted for table in self.tables)

    @property
    def updated(self) -> int:
        return sum(table.updated for table in self.tables)

    @property
    def unchanged(self) -> int:
        return sum(table.unchanged for table in self.tables)

    def to_dict(self) -> dict[str, Any]:
        return {
            "inserted": self.inserted,
            "updated": self.updated,
            "unchanged": self.unchanged,
            "tables": {
                table.table: {
                    "inserted": table.inserted,
                    "updated": table.updated,
                    "unchanged": table.unchanged,
                }
                for table in self.tables
            },
        }


def _quote_identifier(name: str) -> str:
    return f"`{name}`"


def _normalize_existing(spec: TableSpec, row: dict[str, Any]) -> dict[str, object]:
    return spec.normalize_row(row, require_keys=False)


def _fetch_existing(cursor, spec: TableSpec) -> list[dict[str, object]]:
    columns_sql = ", ".join(_quote_identifier(name) for name in spec.column_names)
    cursor.execute(f"SELECT {columns_sql} FROM {_quote_identifier(spec.name)}")
    return [_normalize_existing(spec, row) for row in cursor.fetchall()]


def diff_rows(
    spec: TableSpec,
    incoming_rows: list[dict[str, object]],
    existing_rows: list[dict[str, object]],
) -> tuple[list[dict[str, object]], list[dict[str, object]], int]:
    """Return (new_rows, changed_rows, unchanged_count)."""
    existing_by_key = {spec.key_for(row): row for row in existing_rows}
    new_rows: list[dict[str, object]] = []
    changed_rows: list[dict[str, object]] = []
    unchanged = 0

    for raw_row in incoming_rows:
        row = spec.normalize_row(raw_row)
        key = spec.key_for(row)
        existing = existing_by_key.get(key)
        if existing is None:
            new_rows.append(row)
            continue
        if any(existing[column.name] != row[column.name] for column in spec.columns):
            changed_rows.append(row)
        else:
            unchanged += 1

    return new_rows, changed_rows, unchanged


def _upsert_rows(cursor, spec: TableSpec, rows: list[dict[str, object]]) -> None:
    if not rows:
        return
    columns = list(spec.column_names)
    column_sql = ", ".join(_quote_identifier(name) for name in columns)
    placeholders = ", ".join(["%s"] * len(columns))
    key_columns = set(spec.key_columns)
    assignment_parts = [
        f"{_quote_identifier(name)} = VALUES({_quote_identifier(name)})"
        for name in columns
        if name not in key_columns
    ]
    if spec.touch_updated_at:
        assignment_parts.append("`updated_at` = CURRENT_TIMESTAMP")
    if not assignment_parts:
        raise ValueError(f"Table {spec.name} has no mutable columns to update")

    sql = (
        f"INSERT INTO {_quote_identifier(spec.name)} ({column_sql}) "
        f"VALUES ({placeholders}) ON DUPLICATE KEY UPDATE "
        + ", ".join(assignment_parts)
    )
    params = [tuple(row[name] for name in columns) for row in rows]
    cursor.executemany(sql, params)


def _load_table(
    cursor, spec: TableSpec, incoming_rows: list[dict[str, object]]
) -> TableLoadStats:
    existing_rows = _fetch_existing(cursor, spec)
    new_rows, changed_rows, unchanged = diff_rows(spec, incoming_rows, existing_rows)
    if new_rows or changed_rows:
        _upsert_rows(cursor, spec, new_rows + changed_rows)
    return TableLoadStats(
        table=spec.name,
        inserted=len(new_rows),
        updated=len(changed_rows),
        unchanged=unchanged,
    )


def split_player_bundle(
    rows: list[dict[str, object]],
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    """Split the Silver player bundle into dimension and season-stat rows."""
    player_by_id: dict[object, dict[str, object]] = {}
    player_rank: dict[object, str] = {}
    stats_rows: list[dict[str, object]] = []

    for row in rows:
        normalized = PLAYER_BUNDLE.normalize_row(row)
        player_id = normalized["player_id"]
        season_rank = str(normalized.get("season") or "")
        if player_id not in player_rank or season_rank >= player_rank[player_id]:
            player_rank[player_id] = season_rank
            player_by_id[player_id] = {
                column.name: normalized[column.name] for column in PLAYERS.columns
            }
        stats_rows.append(
            {column.name: normalized[column.name] for column in PLAYER_STATS.columns}
        )

    return list(player_by_id.values()), stats_rows


def load_rows(
    cursor, pipeline: str, rows: list[dict[str, object]]
) -> LoadStats:
    if pipeline == "fixtures":
        return LoadStats(tables=(_load_table(cursor, FIXTURES, rows),))
    if pipeline == "standings":
        return LoadStats(tables=(_load_table(cursor, STANDINGS, rows),))
    if pipeline == "players":
        player_rows, stat_rows = split_player_bundle(rows)
        players_stats = _load_table(cursor, PLAYERS, player_rows)
        stats_stats = _load_table(cursor, PLAYER_STATS, stat_rows)
        return LoadStats(tables=(players_stats, stats_stats))
    raise ValueError(f"Unknown pipeline: {pipeline}")


def load_pipeline(
    manifest: dict[str, Any],
    settings: Settings,
    *,
    rows: list[dict[str, Any]] | None = None,
    validation_summary: dict[str, Any] | None = None,
) -> LoadStats:
    """Load accepted rows, advance the watermark and finish the run log atomically."""
    pipeline = str(manifest["pipeline"])
    run_id = str(manifest["run_id"])
    spec = PIPELINE_SPECS[pipeline]
    if rows is None:
        rows = artifacts.read_silver(
            settings, str(manifest["silver_path"]), spec
        )
    extracted_at = artifacts.parse_iso(str(manifest["extracted_at"]))
    if extracted_at is None:
        raise ValueError(f"Manifest for {run_id} has no extracted_at timestamp")
    source_as_of = artifacts.parse_iso(manifest.get("source_as_of"))
    summary = validation_summary or {
        "accepted_count": len(rows),
        "rejected_count": 0,
        "critical_count": 0,
        "warning_count": 0,
    }
    finished_at = artifacts.utc_now()

    with db_transaction(settings) as (_, cursor):
        stats = load_rows(cursor, pipeline, rows)
        advance_watermark(
            cursor,
            pipeline,
            extracted_at,
            run_id,
            source_as_of,
        )
        run_logging.complete_run_success(
            cursor,
            run_id,
            pipeline,
            stats=stats,
            summary=summary,
            started_at=extracted_at,
            finished_at=finished_at,
        )
    return stats

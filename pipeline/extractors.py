"""Premierlytics extraction functions with cursor pagination guards."""

from __future__ import annotations

from typing import Any

from pipeline.api_client import ApiError
from pipeline.config import Settings


def _require_list(payload: dict[str, Any], key: str, context: str) -> list[Any]:
    value = payload.get(key)
    if not isinstance(value, list):
        raise ApiError(f"{context} returned an unexpected '{key}' shape")
    return value


def extract_standings(client, season_id: str) -> dict[str, Any]:
    payload = client.get(f"/competition-seasons/{season_id}/standings")
    data = payload.get("data")
    if not isinstance(data, dict):
        raise ApiError("Standings endpoint returned an unexpected 'data' shape")
    rows = data.get("rows")
    if not isinstance(rows, list):
        raise ApiError("Standings endpoint returned an unexpected 'rows' shape")
    return payload


def extract_fixtures(
    client, season_id: str, *, page_limit: int = 100
) -> dict[str, Any]:
    all_rows: list[Any] = []
    cursor: str | None = None
    seen_cursors: set[str] = set()
    meta: dict[str, Any] = {}
    page = 0

    while True:
        page += 1
        params: dict[str, Any] = {
            "competition_season_id": season_id,
            "limit": page_limit,
        }
        if cursor:
            params["cursor"] = cursor

        payload = client.get("/fixtures", params)
        batch = _require_list(payload, "data", "Fixtures endpoint")
        all_rows.extend(batch)
        if isinstance(payload.get("meta"), dict):
            meta = payload["meta"]
        pagination = payload.get("pagination") or {}
        if not isinstance(pagination, dict):
            raise ApiError("Fixtures endpoint returned an unexpected pagination shape")

        if not pagination.get("has_more"):
            break
        next_cursor = pagination.get("next_cursor")
        if not next_cursor:
            raise ApiError("Fixtures pagination indicated more pages without a cursor")
        if next_cursor in seen_cursors:
            raise ApiError("Fixtures pagination returned a repeated cursor")
        seen_cursors.add(next_cursor)
        cursor = str(next_cursor)

    return {
        "data": all_rows,
        "pagination": {
            "limit": page_limit,
            "next_cursor": None,
            "has_more": False,
            "pages": page,
        },
        "meta": meta,
    }


def extract_player_stats(
    client, season_id: str, *, page_limit: int = 200
) -> dict[str, Any]:
    all_rows: list[Any] = []
    cursor: str | None = None
    seen_cursors: set[str] = set()
    source_meta: dict[str, Any] = {}
    page = 0

    while True:
        page += 1
        params: dict[str, Any] = {"limit": page_limit, "sort": "-goals"}
        if cursor:
            params["cursor"] = cursor

        payload = client.get(
            f"/competition-seasons/{season_id}/player-stats",
            params,
        )
        batch = _require_list(payload, "data", "Player stats endpoint")
        all_rows.extend(batch)
        if isinstance(payload.get("meta"), dict):
            source_meta = payload["meta"]
        pagination = payload.get("pagination") or {}
        if not isinstance(pagination, dict):
            raise ApiError("Player stats endpoint returned an unexpected pagination shape")

        if not pagination.get("has_more"):
            break
        next_cursor = pagination.get("next_cursor")
        if not next_cursor:
            raise ApiError("Player stats pagination indicated more pages without a cursor")
        if next_cursor in seen_cursors:
            raise ApiError("Player stats pagination returned a repeated cursor")
        seen_cursors.add(next_cursor)
        cursor = str(next_cursor)

    return {
        "data": all_rows,
        "pagination": {
            "limit": page_limit,
            "next_cursor": None,
            "has_more": False,
            "pages": page,
        },
        "meta": {
            **source_meta,
            "rows": len(all_rows),
            "season_id": season_id,
        },
    }


def extract_payload(pipeline: str, client, settings: Settings) -> dict[str, Any]:
    if pipeline == "standings":
        return extract_standings(client, settings.season_id)
    if pipeline == "fixtures":
        return extract_fixtures(
            client, settings.season_id, page_limit=settings.fixtures_page_limit
        )
    if pipeline == "players":
        return extract_player_stats(
            client,
            settings.season_id,
            page_limit=settings.player_stats_page_limit,
        )
    raise ValueError(f"Unknown pipeline: {pipeline}")


def payload_record_count(pipeline: str, payload: dict[str, Any]) -> int:
    if pipeline == "standings":
        data = payload.get("data") or {}
        rows = data.get("rows") if isinstance(data, dict) else None
        return len(rows) if isinstance(rows, list) else 0
    rows = payload.get("data")
    return len(rows) if isinstance(rows, list) else 0

"""Premierlytics extraction functions with strict cursor pagination guards.

Pagination is treated as part of the extraction contract: every page must carry
a well-formed pagination object, every ``has_more=True`` page must include a
new cursor, and repeated/missing cursors raise ``ApiError``. Extraction only
returns after the final page, so callers never persist a partial dataset.
"""

from __future__ import annotations

from typing import Any

from pipeline.api_client import ApiError
from pipeline.config import Settings

MAX_PAGINATION_PAGES = 1000


def _require_list(payload: dict[str, Any], key: str, context: str) -> list[Any]:
    value = payload.get(key)
    if not isinstance(value, list):
        raise ApiError(f"{context} returned an unexpected '{key}' shape")
    return value


def _require_pagination(payload: dict[str, Any], context: str) -> dict[str, Any]:
    """Return a validated pagination object for a paginated endpoint."""
    pagination = payload.get("pagination")
    if not isinstance(pagination, dict):
        raise ApiError(
            f"{context} returned a missing or invalid 'pagination' object"
        )
    if not isinstance(pagination.get("has_more"), bool):
        raise ApiError(
            f"{context} pagination has a missing or invalid 'has_more' flag"
        )
    return pagination


def _next_cursor(
    pagination: dict[str, Any],
    context: str,
    *,
    current_cursor: str | None,
    seen_cursors: set[str],
) -> str | None:
    """Validate and return the next cursor, or ``None`` on the final page."""
    if not pagination["has_more"]:
        return None

    next_cursor = pagination.get("next_cursor")
    if not isinstance(next_cursor, str) or not next_cursor.strip():
        raise ApiError(
            f"{context} pagination indicated more pages without a cursor"
        )
    if next_cursor == current_cursor or next_cursor in seen_cursors:
        raise ApiError(f"{context} pagination returned a repeated cursor")
    seen_cursors.add(next_cursor)
    return next_cursor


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
    context = "Fixtures endpoint"

    while True:
        page += 1
        if page > MAX_PAGINATION_PAGES:
            raise ApiError(
                f"{context} pagination exceeded {MAX_PAGINATION_PAGES} pages"
            )
        params: dict[str, Any] = {
            "competition_season_id": season_id,
            "limit": page_limit,
        }
        if cursor:
            params["cursor"] = cursor

        payload = client.get("/fixtures", params)
        batch = _require_list(payload, "data", context)
        all_rows.extend(batch)
        if isinstance(payload.get("meta"), dict):
            meta = payload["meta"]
        pagination = _require_pagination(payload, context)
        next_cursor = _next_cursor(
            pagination,
            context,
            current_cursor=cursor,
            seen_cursors=seen_cursors,
        )
        if next_cursor is None:
            break
        cursor = next_cursor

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
    context = "Player stats endpoint"

    while True:
        page += 1
        if page > MAX_PAGINATION_PAGES:
            raise ApiError(
                f"{context} pagination exceeded {MAX_PAGINATION_PAGES} pages"
            )
        params: dict[str, Any] = {"limit": page_limit, "sort": "-goals"}
        if cursor:
            params["cursor"] = cursor

        payload = client.get(
            f"/competition-seasons/{season_id}/player-stats",
            params,
        )
        batch = _require_list(payload, "data", context)
        all_rows.extend(batch)
        if isinstance(payload.get("meta"), dict):
            source_meta = payload["meta"]
        pagination = _require_pagination(payload, context)
        next_cursor = _next_cursor(
            pagination,
            context,
            current_cursor=cursor,
            seen_cursors=seen_cursors,
        )
        if next_cursor is None:
            break
        cursor = next_cursor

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


def payload_pagination(
    pipeline: str, payload: dict[str, Any]
) -> dict[str, Any]:
    """Return normalized pagination metadata proving extraction completed.

    Fixtures and player stats are paginated and must end with ``has_more`` set
    to ``False`` and no pending ``next_cursor``. Standings is a single request.
    """
    if pipeline == "standings":
        return {
            "complete": True,
            "has_more": False,
            "next_cursor": None,
            "pages": 1,
        }

    pagination = payload.get("pagination")
    if not isinstance(pagination, dict):
        return {
            "complete": False,
            "has_more": None,
            "next_cursor": None,
            "pages": 0,
        }

    has_more = pagination.get("has_more")
    next_cursor = pagination.get("next_cursor")
    pages = pagination.get("pages")
    complete = (
        isinstance(has_more, bool)
        and has_more is False
        and not next_cursor
        and (pages is None or (isinstance(pages, int) and pages >= 1))
    )
    return {
        "complete": complete,
        "has_more": has_more,
        "next_cursor": next_cursor,
        "pages": pages if isinstance(pages, int) else 0,
        "limit": pagination.get("limit"),
    }

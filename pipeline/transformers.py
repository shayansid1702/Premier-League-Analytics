"""Pure Bronze -> Silver transformations for all pipelines."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pipeline.tables import (
    FIXTURES,
    PLAYER_BUNDLE,
    STANDINGS,
    NormalizationError,
    TableSpec,
)


class TransformError(ValueError):
    """Raised when a source payload cannot be transformed safely."""


@dataclass(frozen=True)
class TransformResult:
    rows: list[dict[str, object]]
    duplicate_rows_skipped: int = 0


def _dedupe(
    rows: list[dict[str, object]], spec: TableSpec, *, keep: str = "last"
) -> tuple[list[dict[str, object]], int]:
    by_key: dict[tuple[object, ...], dict[str, object]] = {}
    skipped = 0
    for row in rows:
        key = spec.key_for(row)
        if key in by_key:
            skipped += 1
            if keep == "first":
                continue
        by_key[key] = row
    return list(by_key.values()), skipped


def _normalize(spec: TableSpec, raw: dict[str, object], context: str) -> dict[str, object]:
    try:
        return spec.normalize_row(raw)
    except NormalizationError as exc:
        raise TransformError(f"{context}: {exc}") from exc


def _require_data_list(payload: dict[str, Any]) -> list[Any]:
    rows = payload.get("data")
    if not isinstance(rows, list):
        raise TransformError("Payload is missing a 'data' list")
    return rows


def transform_fixtures(payload: dict[str, Any]) -> TransformResult:
    rows: list[dict[str, object]] = []
    for index, fixture in enumerate(_require_data_list(payload)):
        if not isinstance(fixture, dict):
            raise TransformError(f"Fixture row {index} is not an object")
        season_info = fixture.get("competition_season") or {}
        home_team = fixture.get("home_team") or {}
        away_team = fixture.get("away_team") or {}
        raw = {
            "fixture_id": fixture.get("id"),
            "season": season_info.get("season") if isinstance(season_info, dict) else None,
            "home_team_id": home_team.get("id") if isinstance(home_team, dict) else None,
            "home_team": home_team.get("name") if isinstance(home_team, dict) else None,
            "away_team_id": away_team.get("id") if isinstance(away_team, dict) else None,
            "away_team": away_team.get("name") if isinstance(away_team, dict) else None,
            "kickoff_at": fixture.get("kickoff_at"),
            "status": fixture.get("status"),
            "home_score": fixture.get("home_score"),
            "away_score": fixture.get("away_score"),
        }
        rows.append(_normalize(FIXTURES, raw, f"Fixture row {index}"))

    deduped, skipped = _dedupe(rows, FIXTURES, keep="last")
    return TransformResult(rows=deduped, duplicate_rows_skipped=skipped)


def transform_standings(payload: dict[str, Any]) -> TransformResult:
    data = payload.get("data")
    if not isinstance(data, dict):
        raise TransformError("Standings payload is missing a 'data' object")
    season_info = data.get("competition_season") or {}
    if not isinstance(season_info, dict):
        raise TransformError("Standings payload has an invalid 'competition_season'")
    competition_season_id = season_info.get("id")
    season_label = season_info.get("season")
    if not competition_season_id or not season_label:
        raise TransformError("Standings payload is missing competition season metadata")

    raw_rows = data.get("rows")
    if not isinstance(raw_rows, list):
        raise TransformError("Standings payload is missing a 'rows' list")

    rows: list[dict[str, object]] = []
    for index, row in enumerate(raw_rows):
        if not isinstance(row, dict):
            raise TransformError(f"Standings row {index} is not an object")
        team = row.get("team") or {}
        if not isinstance(team, dict):
            team = {}
        form = row.get("form")
        if isinstance(form, list):
            form_value = "-".join(str(item) for item in form)
        elif form is None:
            form_value = None
        else:
            form_value = str(form)
        raw = {
            "team_id": team.get("id"),
            "competition_season_id": competition_season_id,
            "season": season_label,
            "position": row.get("position"),
            "team_name": team.get("name"),
            "short_name": team.get("short_name"),
            "played": row.get("played"),
            "won": row.get("won"),
            "drawn": row.get("drawn"),
            "lost": row.get("lost"),
            "goals_for": row.get("goals_for"),
            "goals_against": row.get("goals_against"),
            "goal_difference": row.get("goal_difference"),
            "points": row.get("points"),
            "form": form_value,
        }
        rows.append(_normalize(STANDINGS, raw, f"Standings row {index}"))

    deduped, skipped = _dedupe(rows, STANDINGS, keep="last")
    return TransformResult(rows=deduped, duplicate_rows_skipped=skipped)


_PLAYER_INT_FIELDS = (
    "appearances",
    "starts",
    "minutes",
    "goals",
    "assists",
    "own_goals",
    "penalties_saved",
    "penalties_missed",
    "yellow_cards",
    "red_cards",
    "saves",
    "goals_conceded_on_pitch",
    "tackles",
    "recoveries",
    "clearances_blocks_interceptions",
)

_PLAYER_DECIMAL_FIELDS = (
    "goals_per_90",
    "assists_per_90",
    "saves_per_90",
    "tackles_per_90",
    "recoveries_per_90",
    "clearances_blocks_interceptions_per_90",
)


def _preferred_xg(item: dict[str, Any]) -> dict[str, Any]:
    xg_list = item.get("xg") or []
    if not isinstance(xg_list, list):
        return {}
    entries = [entry for entry in xg_list if isinstance(entry, dict)]
    for entry in entries:
        if entry.get("provider") == "fpl":
            return entry
    return entries[0] if entries else {}


def transform_players(payload: dict[str, Any]) -> TransformResult:
    data_meta = payload.get("meta") if isinstance(payload.get("meta"), dict) else {}
    fallback_season_id = data_meta.get("season_id")

    rows: list[dict[str, object]] = []
    for index, item in enumerate(_require_data_list(payload)):
        if not isinstance(item, dict):
            raise TransformError(f"Player stats row {index} is not an object")
        player = item.get("player") or {}
        team = item.get("team") or {}
        season = item.get("competition_season") or {}
        if not isinstance(player, dict) or not isinstance(team, dict) or not isinstance(season, dict):
            raise TransformError(f"Player stats row {index} has an invalid nested object")

        competition_season_id = season.get("id") or fallback_season_id
        if not competition_season_id:
            raise TransformError(
                f"Player stats row {index} is missing competition season metadata"
            )

        xg = _preferred_xg(item)
        raw: dict[str, object] = {
            "player_id": player.get("id"),
            "known_as": player.get("known_as"),
            "first_name": player.get("first_name"),
            "last_name": player.get("last_name"),
            "team_id": team.get("id"),
            "team_name": team.get("name"),
            "team_short_name": team.get("short_name"),
            "competition_season_id": competition_season_id,
            "season": season.get("season"),
            "xg": xg.get("expected_goals"),
            "xa": xg.get("expected_assists"),
            "xgc": xg.get("expected_goals_conceded"),
            "xg_per_90": xg.get("expected_goals_per_90"),
            "xa_per_90": xg.get("expected_assists_per_90"),
        }
        for field in _PLAYER_INT_FIELDS:
            raw[field] = item.get(field)
        for field in _PLAYER_DECIMAL_FIELDS:
            raw[field] = item.get(field)

        rows.append(_normalize(PLAYER_BUNDLE, raw, f"Player stats row {index}"))

    # Keep the first occurrence, matching the previous Silver deduplication.
    deduped, skipped = _dedupe(rows, PLAYER_BUNDLE, keep="first")
    return TransformResult(rows=deduped, duplicate_rows_skipped=skipped)


def transform_payload(pipeline: str, payload: dict[str, Any]) -> TransformResult:
    if pipeline == "standings":
        return transform_standings(payload)
    if pipeline == "fixtures":
        return transform_fixtures(payload)
    if pipeline == "players":
        return transform_players(payload)
    raise ValueError(f"Unknown pipeline: {pipeline}")

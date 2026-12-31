"""Mock Premierlytics responses and routing client for tests."""

from __future__ import annotations

from copy import deepcopy
from typing import Any


class RoutingClient:
    """Return configured payloads by endpoint, raising configured exceptions."""

    def __init__(self, payloads: dict[str, Any]) -> None:
        self.payloads = payloads
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def _key_for(self, path: str) -> str:
        if path == "/fixtures":
            return "fixtures"
        if path.endswith("/standings"):
            return "standings"
        if path.endswith("/player-stats"):
            return "players"
        raise AssertionError(f"Unexpected API path in test: {path}")

    def get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        params = params or {}
        self.calls.append((path, deepcopy(params)))
        value = self.payloads[self._key_for(path)]
        if isinstance(value, BaseException):
            raise value
        if callable(value):
            return deepcopy(value(path, params))
        return deepcopy(value)


class ScriptedClient:
    def __init__(self, responses: list[Any]) -> None:
        self.responses = list(responses)
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        params = params or {}
        self.calls.append((path, deepcopy(params)))
        if not self.responses:
            raise AssertionError("Mock API received more requests than expected")
        response = self.responses.pop(0)
        if isinstance(response, BaseException):
            raise response
        return deepcopy(response)


def fixture_row(
    fixture_id: str | None,
    *,
    status: str = "scheduled",
    home_score: int | None = None,
    away_score: int | None = None,
    kickoff_at: str = "2026-08-21T19:00:00Z",
    home_id: str = "tem_home",
    home: str = "Arsenal",
    away_id: str = "tem_away",
    away: str = "Coventry City",
    season: str = "2026-27",
    season_id: str = "csn_test",
) -> dict[str, Any]:
    return {
        "id": fixture_id,
        "competition_season": {
            "id": season_id,
            "competition": "Premier League",
            "season": season,
        },
        "home_team": {"id": home_id, "name": home, "short_name": home[:3].upper()},
        "away_team": {"id": away_id, "name": away, "short_name": away[:3].upper()},
        "kickoff_at": kickoff_at,
        "status": status,
        "home_score": home_score,
        "away_score": away_score,
    }


def fixtures_payload(
    rows: list[dict[str, Any]],
    *,
    has_more: bool = False,
    next_cursor: str | None = None,
    data_as_of: str = "2026-12-29T12:00:00Z",
    page_limit: int = 100,
) -> dict[str, Any]:
    return {
        "data": rows,
        "pagination": {
            "limit": page_limit,
            "next_cursor": next_cursor,
            "has_more": has_more,
        },
        "meta": {"data_as_of": data_as_of},
    }


def standings_row(
    team_id: str,
    *,
    position: int = 1,
    team_name: str = "Arsenal",
    short_name: str = "ARS",
    played: int = 17,
    won: int = 11,
    drawn: int = 5,
    lost: int = 1,
    goals_for: int = 29,
    goals_against: int = 15,
    points: int = 38,
    form: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "position": position,
        "tied": False,
        "team": {"id": team_id, "name": team_name, "short_name": short_name},
        "played": played,
        "won": won,
        "drawn": drawn,
        "lost": lost,
        "goals_for": goals_for,
        "goals_against": goals_against,
        "goal_difference": goals_for - goals_against,
        "points": points,
        "form": form if form is not None else ["W", "W", "D", "D", "W"],
    }


def standings_payload(
    rows: list[dict[str, Any]],
    *,
    season_id: str = "csn_test",
    season: str = "2026-27",
    as_of: str = "2026-12-29T12:00:00Z",
) -> dict[str, Any]:
    return {
        "data": {
            "competition_season": {
                "id": season_id,
                "competition": "Premier League",
                "season": season,
            },
            "as_of": as_of,
            "final_only": False,
            "provisional_fixtures": 0,
            "rows": rows,
        },
        "meta": {"data_as_of": as_of},
    }


def player_stats_payload(
    rows: list[dict[str, Any]],
    *,
    season_id: str = "csn_test",
    has_more: bool = False,
    next_cursor: str | None = None,
    page_limit: int = 200,
) -> dict[str, Any]:
    return {
        "data": rows,
        "pagination": {
            "limit": page_limit,
            "next_cursor": next_cursor,
            "has_more": has_more,
        },
        "meta": {"rows": len(rows), "season_id": season_id},
    }


def player_stats_row(
    player_id: str | None,
    *,
    known_as: str = "Player One",
    first_name: str = "Player",
    last_name: str = "One",
    team_id: str = "tem_home",
    team_name: str = "Arsenal",
    team_short_name: str = "ARS",
    season_id: str = "csn_test",
    season: str = "2026-27",
    goals: int = 3,
    assists: int = 2,
    appearances: int = 10,
    starts: int = 10,
    minutes: int = 900,
    xg: float = 2.5,
    xa: float = 1.5,
    yellow_cards: int = 1,
    red_cards: int = 0,
) -> dict[str, Any]:
    return {
        "player": {
            "id": player_id,
            "known_as": known_as,
            "first_name": first_name,
            "last_name": last_name,
        },
        "competition_season": {
            "id": season_id,
            "competition": "Premier League",
            "season": season,
        },
        "team": {
            "id": team_id,
            "name": team_name,
            "short_name": team_short_name,
        },
        "appearances": appearances,
        "starts": starts,
        "minutes": minutes,
        "goals": goals,
        "assists": assists,
        "own_goals": 0,
        "penalties_saved": 0,
        "penalties_missed": 0,
        "yellow_cards": yellow_cards,
        "red_cards": red_cards,
        "saves": 0,
        "goals_conceded_on_pitch": 5,
        "tackles": 3,
        "recoveries": 10,
        "clearances_blocks_interceptions": 4,
        "goals_per_90": 0.30,
        "assists_per_90": 0.20,
        "saves_per_90": 0.0,
        "tackles_per_90": 0.3,
        "recoveries_per_90": 1.0,
        "clearances_blocks_interceptions_per_90": 0.4,
        "provisional_matches": 0,
        "xg": [
            {
                "provider": "fpl",
                "expected_goals": xg,
                "expected_assists": xa,
                "expected_goals_conceded": 1.0,
                "expected_goals_per_90": 0.3,
                "expected_assists_per_90": 0.2,
            }
        ],
    }

"""HTTP endpoint tests against the FastAPI app and an isolated MySQL database."""

from __future__ import annotations

import mysql.connector
import pytest
from fastapi.testclient import TestClient

import backend.main as backend_main
from pipeline.db import db_transaction

SEASON_2026 = "csn_test_2026_27"
SEASON_2027 = "csn_test_2027_28"


def _seed_database(settings) -> None:
    with db_transaction(settings) as (_, cursor):
        cursor.executemany(
            """
            INSERT INTO standings (
                position, team_id, competition_season_id, season, team_name,
                short_name, played, won, drawn, lost, goals_for,
                goals_against, goal_difference, points, form
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            [
                (
                    1, "tem_arsenal", SEASON_2026, "2026-27", "Arsenal",
                    "ARS", 18, 13, 3, 2, 35, 15, 20, 42, "W-W-D-W-W",
                ),
                (
                    15, "tem_manutd", SEASON_2026, "2026-27", "Man Utd",
                    "MUN", 18, 4, 5, 9, 20, 30, -10, 17, "L-D-W-L-L",
                ),
                (
                    1, "tem_liverpool", SEASON_2027, "2027-28", "Liverpool",
                    "LIV", 1, 1, 0, 0, 2, 0, 2, 3, "W",
                ),
            ],
        )
        cursor.executemany(
            """
            INSERT INTO fixtures (
                fixture_id, season, home_team_id, home_team, away_team_id,
                away_team, kickoff_at, status, home_score, away_score
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            [
                (
                    "f_final", "2026-27", "tem_arsenal", "Arsenal",
                    "tem_coventry", "Coventry City", "2026-08-21 19:00:00",
                    "final", 2, 1,
                ),
                (
                    "f_scheduled", "2026-27", "tem_arsenal", "Arsenal",
                    "tem_coventry", "Coventry City", "2026-08-28 19:00:00",
                    "scheduled", None, None,
                ),
            ],
        )
        cursor.executemany(
            """
            INSERT INTO players (
                player_id, known_as, first_name, last_name, team_id,
                team_name, team_short_name
            ) VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            [
                (
                    "p_saka", "Bukayo Saka", "Bukayo", "Saka",
                    "tem_arsenal", "Arsenal", "ARS",
                ),
                (
                    "p_odegaard", "Martin Odegaard", "Martin", "Odegaard",
                    "tem_arsenal", "Arsenal", "ARS",
                ),
                (
                    "p_bruno", "Bruno Fernandes", "Bruno", "Fernandes",
                    "tem_manutd", "Man Utd", "MUN",
                ),
            ],
        )
        cursor.executemany(
            """
            INSERT INTO player_stats (
                player_id, competition_season_id, team_id, team_name,
                team_short_name, season, appearances, starts, minutes,
                goals, assists
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            [
                (
                    "p_saka", SEASON_2026, "tem_arsenal", "Arsenal", "ARS",
                    "2026-27", 18, 18, 1600, 10, 5,
                ),
                (
                    "p_odegaard", SEASON_2026, "tem_arsenal", "Arsenal", "ARS",
                    "2026-27", 17, 16, 1450, 4, 8,
                ),
                (
                    "p_bruno", SEASON_2026, "tem_manutd", "Man Utd", "MUN",
                    "2026-27", 18, 18, 1620, 6, 3,
                ),
            ],
        )


@pytest.fixture
def api_client(test_settings, monkeypatch):
    _seed_database(test_settings)

    def connect():
        return mysql.connector.connect(**test_settings.db_config())

    monkeypatch.setattr(backend_main, "get_db_connection", connect)
    monkeypatch.setenv("SKIP_DB_INIT", "1")
    monkeypatch.setenv("AUTO_BOOTSTRAP", "false")
    monkeypatch.setenv("ENABLE_SCHEDULER", "false")

    with TestClient(backend_main.app) as client:
        yield client


def test_health_endpoint_returns_ok(api_client):
    response = api_client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_endpoint_returns_503_when_database_is_unreachable(
    api_client, monkeypatch
):
    def fail():
        raise RuntimeError("connection refused")

    monkeypatch.setattr(backend_main, "get_db_connection", fail)

    response = api_client.get("/health")

    assert response.status_code == 503
    payload = response.json()
    assert payload["status"] == "error"
    assert "connection refused" in payload["detail"]


def test_root_and_static_frontend_pages_are_served(api_client):
    root = api_client.get("/")
    assert root.status_code == 200
    assert root.headers["content-type"].startswith("text/html")
    assert "Premier League Analytics" in root.text

    players_page = api_client.get("/players.html")
    assert players_page.status_code == 200
    assert players_page.headers["content-type"].startswith("text/html")


def test_standings_endpoint_defaults_to_latest_season_and_filters_by_season(
    api_client,
):
    latest = api_client.get("/api/standings")
    assert latest.status_code == 200
    latest_body = latest.json()
    assert latest_body["count"] == 1
    assert latest_body["standings"][0]["team_id"] == "tem_liverpool"
    assert latest_body["standings"][0]["season"] == "2027-28"

    previous = api_client.get("/api/standings", params={"season": "2026-27"})
    assert previous.status_code == 200
    previous_body = previous.json()
    assert previous_body["count"] == 2
    assert [row["position"] for row in previous_body["standings"]] == [1, 15]
    man_utd = previous_body["standings"][1]
    assert man_utd["team_name"] == "Man Utd"
    assert man_utd["points"] == 17

    missing = api_client.get("/api/standings", params={"season": "2099-00"})
    assert missing.status_code == 200
    assert missing.json() == {"count": 0, "standings": []}


def test_seasons_endpoint_lists_standings_and_fixture_seasons(api_client):
    response = api_client.get("/api/seasons")
    assert response.status_code == 200
    body = response.json()
    assert body == {
        "count": 2,
        "seasons": ["2027-28", "2026-27"],
    }


def test_teams_list_and_team_details_endpoints(api_client):
    latest = api_client.get("/api/teams")
    assert latest.status_code == 200
    assert latest.json()["count"] == 1
    assert latest.json()["teams"][0]["team_id"] == "tem_liverpool"

    previous = api_client.get("/api/teams", params={"season": "2026-27"})
    assert previous.status_code == 200
    teams = previous.json()["teams"]
    assert [team["team_id"] for team in teams] == ["tem_arsenal", "tem_manutd"]

    liverpool = api_client.get("/api/teams/tem_liverpool")
    assert liverpool.status_code == 200
    assert liverpool.json()["team_name"] == "Liverpool"
    assert liverpool.json()["season"] == "2027-28"

    arsenal = api_client.get(
        "/api/teams/tem_arsenal", params={"season": "2026-27"}
    )
    assert arsenal.status_code == 200
    assert arsenal.json()["team_name"] == "Arsenal"
    assert arsenal.json()["season"] == "2026-27"
    assert arsenal.json()["points"] == 42

    missing = api_client.get("/api/teams/tem_missing")
    assert missing.status_code == 404
    assert missing.json()["detail"] == "Team not found"


def test_team_players_endpoint_returns_squad_sorted_by_goals(api_client):
    response = api_client.get("/api/teams/tem_arsenal/players")

    assert response.status_code == 200
    body = response.json()
    assert body["count"] == 2
    assert [player["player_id"] for player in body["players"]] == [
        "p_saka",
        "p_odegaard",
    ]
    assert body["players"][0]["team_name"] == "Arsenal"

    empty = api_client.get("/api/teams/tem_missing/players")
    assert empty.status_code == 200
    assert empty.json() == {"count": 0, "players": []}


def test_fixtures_endpoint_returns_latest_first_with_match_result(api_client):
    response = api_client.get("/api/fixtures")

    assert response.status_code == 200
    body = response.json()
    assert body["count"] == 2
    assert [fixture["fixture_id"] for fixture in body["fixtures"]] == [
        "f_scheduled",
        "f_final",
    ]
    assert body["fixtures"][0]["match_result"] == "Not decided"
    assert body["fixtures"][1]["match_result"] == "Arsenal"


def test_players_endpoint_supports_sort_filter_search_and_pagination(api_client):
    default = api_client.get("/api/players")
    assert default.status_code == 200
    body = default.json()
    assert body["total"] == 3
    assert body["count"] == 3
    assert body["sort"] == "-goals"
    assert [player["player_id"] for player in body["players"]] == [
        "p_saka",
        "p_bruno",
        "p_odegaard",
    ]

    ascending_assists = api_client.get("/api/players", params={"sort": "assists"})
    assert ascending_assists.status_code == 200
    assert [p["player_id"] for p in ascending_assists.json()["players"]] == [
        "p_bruno",
        "p_saka",
        "p_odegaard",
    ]

    team_filter = api_client.get(
        "/api/players", params={"team_id": "tem_arsenal"}
    )
    assert team_filter.status_code == 200
    assert team_filter.json()["total"] == 2
    assert [p["player_id"] for p in team_filter.json()["players"]] == [
        "p_saka",
        "p_odegaard",
    ]

    search = api_client.get("/api/players", params={"search": "Saka"})
    assert search.status_code == 200
    search_body = search.json()
    assert search_body["total"] == 1
    assert search_body["players"][0]["known_as"] == "Bukayo Saka"
    assert search_body["players"][0]["goal_contributions"] == 15

    paginated = api_client.get(
        "/api/players",
        params={"sort": "-goals", "limit": 1, "offset": 1},
    )
    assert paginated.status_code == 200
    page = paginated.json()
    assert page["total"] == 3
    assert page["count"] == 1
    assert page["limit"] == 1
    assert page["offset"] == 1
    assert page["players"][0]["player_id"] == "p_bruno"


def test_players_endpoint_validates_sort_and_pagination(api_client):
    invalid_sort = api_client.get("/api/players", params={"sort": "not_a_field"})
    assert invalid_sort.status_code == 400
    assert "Invalid sort field 'not_a_field'" in invalid_sort.json()["detail"]

    injection_attempt = api_client.get(
        "/api/players", params={"sort": "-goals; DROP TABLE players"}
    )
    assert injection_attempt.status_code == 400

    for params in ({"limit": 0}, {"limit": 201}, {"offset": -1}):
        response = api_client.get("/api/players", params=params)
        assert response.status_code == 422


def test_historical_player_rows_keep_their_season_team(api_client, test_settings):
    with db_transaction(test_settings) as (_, cursor):
        cursor.execute(
            """
            INSERT INTO players (
                player_id, known_as, first_name, last_name, team_id,
                team_name, team_short_name
            ) VALUES ('p_transfer', 'Transferred Player', 'Transferred', 'Player',
                      'tem_manutd', 'Man Utd', 'MUN')
            """
        )
        cursor.executemany(
            """
            INSERT INTO player_stats (
                player_id, competition_season_id, team_id, team_name,
                team_short_name, season, appearances, starts, minutes,
                goals, assists
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            [
                (
                    "p_transfer", SEASON_2026, "tem_arsenal", "Arsenal", "ARS",
                    "2026-27", 18, 18, 1500, 9, 4,
                ),
                (
                    "p_transfer", SEASON_2027, "tem_manutd", "Man Utd", "MUN",
                    "2027-28", 1, 1, 90, 1, 0,
                ),
            ],
        )

    response = api_client.get(
        "/api/players", params={"search": "Transferred"}
    )
    assert response.status_code == 200
    rows = response.json()["players"]
    # Default sort is -goals, so the 2026-27 row (9 goals) comes first.
    assert [
        (row["season"], row["team_id"], row["team_name"], row["team_short_name"])
        for row in rows
    ] == [
        ("2026-27", "tem_arsenal", "Arsenal", "ARS"),
        ("2027-28", "tem_manutd", "Man Utd", "MUN"),
    ]

    latest = api_client.get("/api/players/p_transfer")
    assert latest.status_code == 200
    assert latest.json()["season"] == "2027-28"
    assert latest.json()["team_id"] == "tem_manutd"
    assert latest.json()["team_name"] == "Man Utd"


def test_player_detail_endpoint_returns_player_or_404(api_client):
    response = api_client.get("/api/players/p_saka")

    assert response.status_code == 200
    player = response.json()
    assert player["known_as"] == "Bukayo Saka"
    assert player["goals"] == 10
    assert player["assists"] == 5
    assert player["goal_contributions"] == 15

    missing = api_client.get("/api/players/p_missing")
    assert missing.status_code == 404
    assert missing.json()["detail"] == "Player not found"

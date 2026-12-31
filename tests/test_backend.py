"""Backend standings API compatibility tests."""

from __future__ import annotations

import mysql.connector
import pytest
from fastapi import HTTPException

import backend.main as backend_main
from pipeline.db import db_transaction


def _use_settings_database(monkeypatch, settings):
    def connect():
        return mysql.connector.connect(**settings.db_config())

    monkeypatch.setattr(backend_main, "get_db_connection", connect)


def test_standings_api_works_before_migration(legacy_settings, monkeypatch):
    with db_transaction(legacy_settings) as (_, cursor):
        cursor.execute(
            """
            INSERT INTO standings (
                position, team_id, team_name, short_name, played, won, drawn,
                lost, goals_for, goals_against, goal_difference, points, form
            ) VALUES (1, 'tem_legacy', 'Legacy FC', 'LEG', 17, 11, 5, 1, 29, 15, 14, 38, 'W-W-D-D-W')
            """
        )

    _use_settings_database(monkeypatch, legacy_settings)

    standings = backend_main.get_standings(season=None)
    assert standings["count"] == 1
    assert standings["standings"][0]["team_id"] == "tem_legacy"
    assert standings["standings"][0]["points"] == 38

    teams = backend_main.get_teams(season=None)
    assert teams["count"] == 1
    assert teams["teams"][0]["team_id"] == "tem_legacy"
    assert teams["teams"][0]["season"] is None

    team = backend_main.get_team_details("tem_legacy", season=None)
    assert team["team_name"] == "Legacy FC"

    seasons = backend_main.get_seasons()
    assert seasons == {"count": 0, "seasons": []}

    with pytest.raises(HTTPException) as exc_info:
        backend_main.get_team_details("tem_missing", season=None)
    assert exc_info.value.status_code == 404


def test_standings_api_defaults_to_latest_season_after_migration(test_settings, monkeypatch):
    with db_transaction(test_settings) as (_, cursor):
        for season_id, season, points in [
            ("csn_prev", "2026-27", 38),
            ("csn_next", "2027-28", 3),
        ]:
            cursor.execute(
                """
                INSERT INTO standings (
                    position, team_id, competition_season_id, season, team_name,
                    short_name, played, won, drawn, lost, goals_for, goals_against,
                    goal_difference, points, form
                ) VALUES (1, 'tem_1', %s, %s, 'Arsenal', 'ARS', 1, 1, 0, 0, 2, 0, 2, %s, 'W')
                """,
                (season_id, season, points),
            )

    _use_settings_database(monkeypatch, test_settings)

    latest = backend_main.get_standings(season=None)
    assert latest["count"] == 1
    assert latest["standings"][0]["season"] == "2027-28"
    assert latest["standings"][0]["points"] == 3

    previous = backend_main.get_standings(season="2026-27")
    assert previous["count"] == 1
    assert previous["standings"][0]["season"] == "2026-27"
    assert previous["standings"][0]["points"] == 38

    assert backend_main.get_standings(season="2099-00")["count"] == 0

    latest_team = backend_main.get_team_details("tem_1", season=None)
    assert latest_team["season"] == "2027-28"

    previous_team = backend_main.get_team_details("tem_1", season="2026-27")
    assert previous_team["season"] == "2026-27"

    teams_latest = backend_main.get_teams(season=None)
    assert teams_latest["teams"][0]["season"] == "2027-28"

    teams_previous = backend_main.get_teams(season="2026-27")
    assert teams_previous["teams"][0]["season"] == "2026-27"

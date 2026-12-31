"""Unit tests for the pure Bronze -> Silver ETL transformations."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime
from decimal import Decimal

import pytest

from pipeline.tables import parse_utc_datetime
from pipeline.transformers import (
    TransformError,
    transform_fixtures,
    transform_payload,
    transform_players,
    transform_standings,
)
from tests.fakes import (
    fixture_row,
    fixtures_payload,
    player_stats_payload,
    player_stats_row,
    standings_payload,
    standings_row,
)


def test_transform_fixtures_flattens_fields_and_converts_kickoff_to_utc():
    result = transform_fixtures(
        fixtures_payload(
            [
                fixture_row(
                    "f1",
                    status="final",
                    home_score=2,
                    away_score=1,
                    kickoff_at="2026-08-21T21:00:00+02:00",
                )
            ]
        )
    )

    assert result.duplicate_rows_skipped == 0
    assert result.rows == [
        {
            "fixture_id": "f1",
            "season": "2026-27",
            "home_team_id": "tem_home",
            "home_team": "Arsenal",
            "away_team_id": "tem_away",
            "away_team": "Coventry City",
            "kickoff_at": datetime(2026, 8, 21, 19, 0, 0),
            "status": "final",
            "home_score": 2,
            "away_score": 1,
        }
    ]


def test_transform_fixtures_deduplicates_keeping_the_latest_row():
    result = transform_fixtures(
        fixtures_payload(
            [
                fixture_row("f_dup", status="scheduled"),
                fixture_row(
                    "f_dup", status="final", home_score=3, away_score=0
                ),
            ]
        )
    )

    assert result.duplicate_rows_skipped == 1
    assert len(result.rows) == 1
    assert result.rows[0]["status"] == "final"
    assert result.rows[0]["home_score"] == 3
    assert result.rows[0]["away_score"] == 0


def test_transform_fixtures_rejects_missing_payload_and_stable_key():
    with pytest.raises(TransformError, match="missing a 'data' list"):
        transform_fixtures({"meta": {}})

    with pytest.raises(TransformError, match="Fixture row 0 is not an object"):
        transform_fixtures({"data": ["not-an-object"]})

    with pytest.raises(TransformError, match="Fixture row 0.*fixture_id"):
        transform_fixtures(fixtures_payload([fixture_row(None)]))


def test_transform_standings_flattens_team_and_joins_form():
    result = transform_standings(
        standings_payload(
            [
                standings_row(
                    "tem_arsenal",
                    position=1,
                    team_name="Arsenal",
                    short_name="ARS",
                    form=["W", "D", "L"],
                )
            ],
            season_id="csn_2026_27",
            season="2026-27",
        )
    )

    assert result.duplicate_rows_skipped == 0
    assert result.rows == [
        {
            "team_id": "tem_arsenal",
            "competition_season_id": "csn_2026_27",
            "season": "2026-27",
            "position": 1,
            "team_name": "Arsenal",
            "short_name": "ARS",
            "played": 17,
            "won": 11,
            "drawn": 5,
            "lost": 1,
            "goals_for": 29,
            "goals_against": 15,
            "goal_difference": 14,
            "points": 38,
            "form": "W-D-L",
        }
    ]


def test_transform_standings_requires_competition_season_metadata():
    payload = standings_payload([standings_row("tem_1")])
    del payload["data"]["competition_season"]["id"]
    with pytest.raises(TransformError, match="competition season metadata"):
        transform_standings(payload)

    payload = standings_payload([standings_row("tem_1")])
    del payload["data"]["competition_season"]["season"]
    with pytest.raises(TransformError, match="competition season metadata"):
        transform_standings(payload)

    with pytest.raises(TransformError, match="missing a 'data' object"):
        transform_standings({"data": []})


def test_transform_players_maps_identity_stats_and_prefers_fpl_xg():
    row = player_stats_row(
        "p1",
        known_as="Player One",
        first_name="First",
        last_name="Last",
        team_id="tem_arsenal",
        team_name="Arsenal",
        team_short_name="ARS",
        goals=7,
        assists=4,
        minutes=1234,
    )
    row["xg"] = [
        {
            "provider": "opta",
            "expected_goals": 9.99,
            "expected_assists": 8.88,
            "expected_goals_conceded": 7.77,
            "expected_goals_per_90": 0.99,
            "expected_assists_per_90": 0.88,
        },
        {
            "provider": "fpl",
            "expected_goals": 6.126,
            "expected_assists": 3.114,
            "expected_goals_conceded": 5.5,
            "expected_goals_per_90": 0.446,
            "expected_assists_per_90": 0.227,
        },
    ]

    result = transform_players(player_stats_payload([row]))

    assert result.duplicate_rows_skipped == 0
    assert len(result.rows) == 1
    transformed = result.rows[0]
    assert transformed["player_id"] == "p1"
    assert transformed["known_as"] == "Player One"
    assert transformed["team_id"] == "tem_arsenal"
    assert transformed["team_name"] == "Arsenal"
    assert transformed["competition_season_id"] == "csn_test"
    assert transformed["season"] == "2026-27"
    assert transformed["goals"] == 7
    assert transformed["assists"] == 4
    assert transformed["minutes"] == 1234
    assert transformed["goals_per_90"] == Decimal("0.30")
    assert transformed["xg"] == Decimal("6.13")
    assert transformed["xa"] == Decimal("3.11")
    assert transformed["xgc"] == Decimal("5.50")
    assert transformed["xg_per_90"] == Decimal("0.45")
    assert transformed["xa_per_90"] == Decimal("0.23")


def test_transform_players_deduplicates_keeping_the_first_row():
    first = player_stats_row("p_dup", known_as="First Name")
    second = player_stats_row("p_dup", known_as="Second Name")

    result = transform_players(player_stats_payload([first, second]))

    assert result.duplicate_rows_skipped == 1
    assert len(result.rows) == 1
    assert result.rows[0]["known_as"] == "First Name"


def test_transform_players_uses_meta_season_fallback_and_validates_metadata():
    row = deepcopy(player_stats_row("p1"))
    row["competition_season"] = {}
    payload = player_stats_payload([row], season_id="csn_meta")
    result = transform_players(payload)
    assert result.rows[0]["competition_season_id"] == "csn_meta"

    missing_everywhere = player_stats_payload([row], season_id=None)
    with pytest.raises(TransformError, match="missing competition season metadata"):
        transform_players(missing_everywhere)


def test_transform_players_rejects_missing_player_id():
    with pytest.raises(TransformError, match="Player stats row 0.*player_id"):
        transform_players(player_stats_payload([player_stats_row(None)]))


def test_transform_payload_dispatches_known_pipelines_and_rejects_unknown():
    assert transform_payload(
        "fixtures", fixtures_payload([fixture_row("f1")])
    ).rows[0]["fixture_id"] == "f1"
    assert transform_payload(
        "standings", standings_payload([standings_row("tem_1")])
    ).rows[0]["team_id"] == "tem_1"
    assert transform_payload(
        "players", player_stats_payload([player_stats_row("p1")])
    ).rows[0]["player_id"] == "p1"

    with pytest.raises(ValueError, match="Unknown pipeline"):
        transform_payload("unknown", {})


def test_parse_utc_datetime_handles_iso_strings_and_naive_values():
    assert parse_utc_datetime("2026-08-21T19:00:00Z") == datetime(
        2026, 8, 21, 19, 0, 0
    )
    assert parse_utc_datetime("2026-08-21T21:00:00+02:00") == datetime(
        2026, 8, 21, 19, 0, 0
    )
    assert parse_utc_datetime("") is None
    assert parse_utc_datetime(None) is None

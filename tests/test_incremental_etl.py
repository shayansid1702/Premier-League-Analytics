"""Phase 2 incremental ETL tests against an isolated MySQL test database."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

import pipeline.loaders as loaders_module
from pipeline import artifacts
from pipeline.api_client import ApiError
from pipeline.db import db_transaction, fetch_all_dicts
from pipeline.runner import extract_run, run_load, run_pipeline, run_transform
from pipeline.transformers import TransformError
from pipeline.validation import ValidationError
from pipeline.watermarks import get_watermark
from tests.fakes import (
    RoutingClient,
    ScriptedClient,
    fixture_row,
    fixtures_payload,
    player_stats_payload,
    player_stats_row,
    standings_payload,
    standings_row,
)

UTC = timezone.utc


def _naive(moment: datetime) -> datetime:
    return moment.astimezone(UTC).replace(tzinfo=None)


def _watermark(settings, pipeline: str):
    with db_transaction(settings) as (_, cursor):
        return get_watermark(cursor, pipeline)


def test_fixture_pipeline_is_incremental_idempotent_and_handles_corrections(
    test_settings,
):
    fixtures = {
        "fixtures": fixtures_payload(
            [
                fixture_row("f1", status="scheduled"),
                fixture_row(
                    "f2",
                    status="final",
                    home_score=1,
                    away_score=0,
                    kickoff_at="2026-08-22T14:00:00Z",
                ),
                fixture_row(
                    "f3",
                    status="final",
                    home_score=2,
                    away_score=2,
                    kickoff_at="2026-08-23T16:30:00Z",
                ),
                fixture_row(
                    "f5",
                    status="final",
                    home_score=0,
                    away_score=0,
                    kickoff_at="2026-08-29T14:00:00Z",
                ),
            ]
        )
    }
    client = RoutingClient(fixtures)
    t1 = datetime(2026, 12, 29, 10, 0, 0, tzinfo=UTC)

    first = run_pipeline("fixtures", test_settings, client=client, now=t1)
    assert first["stage"] == "loaded"
    assert first["load"]["inserted"] == 4
    assert first["load"]["updated"] == 0
    assert first["load"]["unchanged"] == 0
    assert (test_settings.data_dir / first["bronze_path"]).exists()
    assert (test_settings.data_dir / first["silver_path"]).exists()
    assert (test_settings.data_dir / "silver" / "fixtures_clean.csv").exists()
    assert (
        artifacts.read_latest_manifest(test_settings, "fixtures", "load")["run_id"]
        == first["run_id"]
    )

    rows = fetch_all_dicts(
        test_settings,
        "SELECT fixture_id, status, home_score, away_score FROM fixtures ORDER BY fixture_id",
    )
    assert rows == [
        {"fixture_id": "f1", "status": "scheduled", "home_score": None, "away_score": None},
        {"fixture_id": "f2", "status": "final", "home_score": 1, "away_score": 0},
        {"fixture_id": "f3", "status": "final", "home_score": 2, "away_score": 2},
        {"fixture_id": "f5", "status": "final", "home_score": 0, "away_score": 0},
    ]
    watermark = _watermark(test_settings, "fixtures")
    assert watermark.watermark_utc == _naive(t1)
    assert watermark.last_run_id == first["run_id"]
    assert watermark.source_as_of == _naive(datetime(2026, 12, 29, 12, 0, tzinfo=UTC))

    # Repeated run with identical source data: zero writes, no duplicates.
    t2 = t1 + timedelta(minutes=5)
    second = run_pipeline("fixtures", test_settings, client=client, now=t2)
    assert second["load"] == {
        "inserted": 0,
        "updated": 0,
        "unchanged": 4,
        "tables": {
            "fixtures": {"inserted": 0, "updated": 0, "unchanged": 4}
        },
    }
    duplicate_keys = fetch_all_dicts(
        test_settings,
        """
        SELECT fixture_id, COUNT(*) AS copies
        FROM fixtures
        GROUP BY fixture_id
        HAVING COUNT(*) > 1
        """,
    )
    assert duplicate_keys == []
    assert fetch_all_dicts(test_settings, "SELECT COUNT(*) AS c FROM fixtures") == [
        {"c": 4}
    ]
    watermark = _watermark(test_settings, "fixtures")
    assert watermark.watermark_utc == _naive(t2)
    assert watermark.last_run_id == second["run_id"]

    # Third source snapshot:
    # - f1 transitions scheduled -> final with a score
    # - f2 has a corrected final score
    # - f3 has a corrected status (final -> scheduled) with cleared scores
    # - f4 is new
    # - f5 is omitted and must remain intact as history
    fixtures["fixtures"] = fixtures_payload(
        [
            fixture_row("f1", status="final", home_score=2, away_score=1),
            fixture_row(
                "f2",
                status="final",
                home_score=2,
                away_score=0,
                kickoff_at="2026-08-22T14:00:00Z",
            ),
            fixture_row("f3", status="scheduled"),
            fixture_row(
                "f4",
                status="scheduled",
                kickoff_at="2026-09-12T14:00:00Z",
            ),
        ]
    )
    t3 = t2 + timedelta(minutes=5)
    third = run_pipeline("fixtures", test_settings, client=client, now=t3)
    assert third["load"]["inserted"] == 1
    assert third["load"]["updated"] == 3
    assert third["load"]["unchanged"] == 0

    rows = fetch_all_dicts(
        test_settings,
        "SELECT fixture_id, status, home_score, away_score FROM fixtures ORDER BY fixture_id",
    )
    assert rows == [
        {"fixture_id": "f1", "status": "final", "home_score": 2, "away_score": 1},
        {"fixture_id": "f2", "status": "final", "home_score": 2, "away_score": 0},
        {"fixture_id": "f3", "status": "scheduled", "home_score": None, "away_score": None},
        {"fixture_id": "f4", "status": "scheduled", "home_score": None, "away_score": None},
        {"fixture_id": "f5", "status": "final", "home_score": 0, "away_score": 0},
    ]
    watermark = _watermark(test_settings, "fixtures")
    assert watermark.watermark_utc == _naive(t3)
    assert watermark.last_run_id == third["run_id"]


def test_staged_extract_transform_load_flow_uses_explicit_manifests(test_settings):
    client = RoutingClient(
        {
            "fixtures": fixtures_payload(
                [fixture_row("f1", status="scheduled")]
            )
        }
    )
    t1 = datetime(2026, 12, 29, 10, 0, 0, tzinfo=UTC)

    extracted = extract_run("fixtures", test_settings, client=client, now=t1)
    assert extracted["stage"] == "extracted"
    assert _watermark(test_settings, "fixtures") is None
    run_log = fetch_all_dicts(
        test_settings,
        "SELECT status, current_stage, extracted_count FROM etl_run_logs WHERE run_id = %s",
        (extracted["run_id"],),
    )[0]
    assert run_log == {
        "status": "running",
        "current_stage": "extract",
        "extracted_count": 1,
    }

    transformed = run_transform("fixtures", test_settings)
    assert transformed["stage"] == "transformed"
    assert transformed["run_id"] == extracted["run_id"]
    assert artifacts.read_latest_manifest(test_settings, "fixtures", "transform")[
        "run_id"
    ] == extracted["run_id"]
    run_log = fetch_all_dicts(
        test_settings,
        "SELECT status, current_stage, transformed_count FROM etl_run_logs WHERE run_id = %s",
        (extracted["run_id"],),
    )[0]
    assert run_log == {
        "status": "running",
        "current_stage": "transform",
        "transformed_count": 1,
    }

    loaded = run_load("fixtures", test_settings)
    assert loaded["stage"] == "loaded"
    assert loaded["run_id"] == extracted["run_id"]
    assert loaded["load"]["inserted"] == 1
    assert _watermark(test_settings, "fixtures").watermark_utc == _naive(t1)
    run_log = fetch_all_dicts(
        test_settings,
        "SELECT status, current_stage, accepted_count, inserted_count FROM etl_run_logs WHERE run_id = %s",
        (extracted["run_id"],),
    )[0]
    assert run_log == {
        "status": "success",
        "current_stage": "load",
        "accepted_count": 1,
        "inserted_count": 1,
    }


def test_load_failure_rolls_back_rows_and_does_not_advance_watermark(
    test_settings, monkeypatch
):
    fixtures = {
        "fixtures": fixtures_payload(
            [fixture_row("f1", status="scheduled")]
        )
    }
    client = RoutingClient(fixtures)
    t1 = datetime(2026, 12, 29, 10, 0, 0, tzinfo=UTC)
    first = run_pipeline("fixtures", test_settings, client=client, now=t1)

    def boom(*args, **kwargs):
        raise RuntimeError("simulated watermark write failure")

    monkeypatch.setattr(loaders_module, "advance_watermark", boom)

    fixtures["fixtures"] = fixtures_payload(
        [
            fixture_row("f1", status="final", home_score=4, away_score=0),
            fixture_row("f2", status="scheduled"),
        ]
    )
    t2 = t1 + timedelta(minutes=5)
    with pytest.raises(RuntimeError, match="simulated watermark write failure"):
        run_pipeline("fixtures", test_settings, client=client, now=t2)

    # The upserts happened before the simulated failure, but were rolled back
    # with the watermark update because they share one transaction.
    rows = fetch_all_dicts(
        test_settings,
        "SELECT fixture_id, status, home_score, away_score FROM fixtures ORDER BY fixture_id",
    )
    assert rows == [
        {"fixture_id": "f1", "status": "scheduled", "home_score": None, "away_score": None}
    ]
    watermark = _watermark(test_settings, "fixtures")
    assert watermark.watermark_utc == _naive(t1)
    assert watermark.last_run_id == first["run_id"]

    failed_logs = fetch_all_dicts(
        test_settings,
        """
        SELECT status, current_stage, error_message, finished_at
        FROM etl_run_logs
        WHERE pipeline_name = 'fixtures' AND status = 'failed'
        ORDER BY started_at DESC
        LIMIT 1
        """,
    )
    assert len(failed_logs) == 1
    assert failed_logs[0]["current_stage"] == "load"
    assert "simulated watermark write failure" in failed_logs[0]["error_message"]
    assert failed_logs[0]["finished_at"] is not None

    # After the failure is resolved, the same snapshot loads cleanly.
    monkeypatch.undo()
    retry = run_pipeline("fixtures", test_settings, client=client, now=t2)
    assert retry["load"]["inserted"] == 1
    assert retry["load"]["updated"] == 1
    rows = fetch_all_dicts(
        test_settings,
        "SELECT fixture_id, status, home_score, away_score FROM fixtures ORDER BY fixture_id",
    )
    assert rows == [
        {"fixture_id": "f1", "status": "final", "home_score": 4, "away_score": 0},
        {"fixture_id": "f2", "status": "scheduled", "home_score": None, "away_score": None},
    ]
    watermark = _watermark(test_settings, "fixtures")
    assert watermark.watermark_utc == _naive(t2)
    assert watermark.last_run_id == retry["run_id"]


@pytest.mark.parametrize(
    ("pipeline", "responses"),
    [
        (
            "fixtures",
            [
                fixtures_payload(
                    [fixture_row("f1")], has_more=True, next_cursor="c2"
                ),
                fixtures_payload(
                    [fixture_row("f2")], has_more=True, next_cursor="c2"
                ),
            ],
        ),
        (
            "players",
            [
                {
                    "data": [player_stats_row("p1")],
                    "pagination": {"has_more": True, "next_cursor": "same"},
                },
                {
                    "data": [player_stats_row("p2")],
                    "pagination": {"has_more": True, "next_cursor": "same"},
                },
            ],
        ),
    ],
)
def test_pagination_failure_fails_task_and_saves_no_partial_dataset(
    test_settings, pipeline, responses
):
    t1 = datetime(2026, 12, 29, 10, 0, 0, tzinfo=UTC)

    with pytest.raises(ApiError, match="repeated cursor"):
        extract_run(
            pipeline,
            test_settings,
            client=ScriptedClient(responses),
            now=t1,
        )

    bronze_dir = test_settings.data_dir / "bronze"
    assert not bronze_dir.exists() or list(bronze_dir.glob("*.json")) == []
    assert not (
        test_settings.data_dir / "manifests" / f"latest_{pipeline}_extract.json"
    ).exists()

    failed_logs = fetch_all_dicts(
        test_settings,
        """
        SELECT status, current_stage, error_message
        FROM etl_run_logs
        WHERE pipeline_name = %s
        ORDER BY started_at DESC
        LIMIT 1
        """,
        (pipeline,),
    )
    assert len(failed_logs) == 1
    assert failed_logs[0]["status"] == "failed"
    assert failed_logs[0]["current_stage"] == "extract"
    assert "repeated cursor" in failed_logs[0]["error_message"]


def test_load_aborts_when_manifest_pagination_is_incomplete(test_settings):
    client = RoutingClient(
        {"fixtures": fixtures_payload([fixture_row("f1", status="scheduled")])}
    )
    t1 = datetime(2026, 12, 29, 10, 0, 0, tzinfo=UTC)
    extracted = extract_run("fixtures", test_settings, client=client, now=t1)
    transformed = run_transform("fixtures", test_settings)
    assert extracted["pagination"]["complete"] is True

    transformed["pagination"] = {
        "complete": False,
        "has_more": True,
        "next_cursor": "unfetched-page",
        "pages": 1,
    }
    artifacts.save_manifest(test_settings, transformed)

    with pytest.raises(ValidationError, match="pagination is incomplete"):
        run_load("fixtures", test_settings)

    assert fetch_all_dicts(test_settings, "SELECT COUNT(*) AS c FROM fixtures") == [
        {"c": 0}
    ]
    assert _watermark(test_settings, "fixtures") is None


def test_extract_failure_does_not_advance_watermark(test_settings):
    payloads = {
        "fixtures": fixtures_payload([fixture_row("f1", status="scheduled")])
    }
    client = RoutingClient(payloads)
    t1 = datetime(2026, 12, 29, 10, 0, 0, tzinfo=UTC)
    first = run_pipeline("fixtures", test_settings, client=client, now=t1)
    latest_before = artifacts.read_latest_manifest(test_settings, "fixtures", "extract")

    payloads["fixtures"] = ApiError("upstream outage")
    t2 = t1 + timedelta(minutes=5)
    with pytest.raises(ApiError, match="upstream outage"):
        run_pipeline("fixtures", test_settings, client=client, now=t2)

    watermark = _watermark(test_settings, "fixtures")
    assert watermark.watermark_utc == _naive(t1)
    assert watermark.last_run_id == first["run_id"]
    assert artifacts.read_latest_manifest(
        test_settings, "fixtures", "extract"
    )["run_id"] == latest_before["run_id"]

    failed_logs = fetch_all_dicts(
        test_settings,
        """
        SELECT status, current_stage, error_message, finished_at
        FROM etl_run_logs
        WHERE pipeline_name = 'fixtures' AND status = 'failed'
        """,
    )
    assert len(failed_logs) == 1
    assert failed_logs[0]["current_stage"] == "extract"
    assert "upstream outage" in failed_logs[0]["error_message"]
    assert failed_logs[0]["finished_at"] is not None


def test_transform_failure_does_not_advance_watermark(test_settings):
    fixtures = {
        "fixtures": fixtures_payload([fixture_row("f1", status="scheduled")])
    }
    client = RoutingClient(fixtures)
    t1 = datetime(2026, 12, 29, 10, 0, 0, tzinfo=UTC)
    first = run_pipeline("fixtures", test_settings, client=client, now=t1)

    fixtures["fixtures"] = fixtures_payload([fixture_row(None)])
    t2 = t1 + timedelta(minutes=5)
    with pytest.raises(TransformError, match="Missing stable key"):
        run_pipeline("fixtures", test_settings, client=client, now=t2)

    watermark = _watermark(test_settings, "fixtures")
    assert watermark.watermark_utc == _naive(t1)
    assert watermark.last_run_id == first["run_id"]
    assert fetch_all_dicts(test_settings, "SELECT COUNT(*) AS c FROM fixtures") == [
        {"c": 1}
    ]

    failed_logs = fetch_all_dicts(
        test_settings,
        """
        SELECT run_id, status, current_stage, error_message
        FROM etl_run_logs
        WHERE pipeline_name = 'fixtures' AND status = 'failed'
        """,
    )
    assert len(failed_logs) == 1
    assert failed_logs[0]["current_stage"] == "transform"
    assert "Missing stable key" in failed_logs[0]["error_message"]
    quality_logs = fetch_all_dicts(
        test_settings,
        """
        SELECT rule_name, severity, outcome
        FROM data_quality_logs
        WHERE run_id = %s
        """,
        (failed_logs[0]["run_id"],),
    )
    assert quality_logs == [
        {
            "rule_name": "transform.failure",
            "severity": "critical",
            "outcome": "failed",
        }
    ]


def test_standings_pipeline_is_idempotent_and_keeps_previous_seasons(test_settings):
    payloads = {
        "standings": standings_payload(
            [
                standings_row("tem_1", position=1, points=38),
                standings_row("tem_2", position=2, team_name="Man City", short_name="MCI", points=35),
            ],
            season_id="csn_season_a",
            season="2026-27",
        )
    }
    client = RoutingClient(payloads)
    t1 = datetime(2026, 12, 29, 10, 0, 0, tzinfo=UTC)

    first = run_pipeline("standings", test_settings, client=client, now=t1)
    assert first["load"]["inserted"] == 2

    t2 = t1 + timedelta(minutes=5)
    second = run_pipeline("standings", test_settings, client=client, now=t2)
    assert second["load"] == {
        "inserted": 0,
        "updated": 0,
        "unchanged": 2,
        "tables": {
            "standings": {"inserted": 0, "updated": 0, "unchanged": 2}
        },
    }

    # Same season, changed points for one team.
    payloads["standings"] = standings_payload(
        [
            standings_row("tem_1", position=1, points=40),
            standings_row("tem_2", position=2, team_name="Man City", short_name="MCI", points=35),
        ],
        season_id="csn_season_a",
        season="2026-27",
    )
    t3 = t2 + timedelta(minutes=5)
    third = run_pipeline("standings", test_settings, client=client, now=t3)
    assert third["load"]["inserted"] == 0
    assert third["load"]["updated"] == 1
    assert third["load"]["unchanged"] == 1

    # A new season with the same teams inserts new rows and preserves history.
    payloads["standings"] = standings_payload(
        [
            standings_row("tem_1", position=1, played=1, won=1, drawn=0, lost=0, points=3),
            standings_row(
                "tem_2",
                position=2,
                team_name="Man City",
                short_name="MCI",
                played=1,
                won=0,
                drawn=1,
                lost=0,
                points=1,
            ),
        ],
        season_id="csn_season_b",
        season="2027-28",
    )
    t4 = t3 + timedelta(minutes=5)
    fourth = run_pipeline("standings", test_settings, client=client, now=t4)
    assert fourth["load"]["inserted"] == 2
    assert fourth["load"]["updated"] == 0

    rows = fetch_all_dicts(
        test_settings,
        """
        SELECT season, competition_season_id, points
        FROM standings
        WHERE team_id = 'tem_1'
        ORDER BY season
        """,
    )
    assert rows == [
        {
            "season": "2026-27",
            "competition_season_id": "csn_season_a",
            "points": 40,
        },
        {
            "season": "2027-28",
            "competition_season_id": "csn_season_b",
            "points": 3,
        },
    ]
    assert fetch_all_dicts(test_settings, "SELECT COUNT(*) AS c FROM gold_standings") == [
        {"c": 4}
    ]
    watermark = _watermark(test_settings, "standings")
    assert watermark.watermark_utc == _naive(t4)
    assert watermark.last_run_id == fourth["run_id"]


def test_player_pipeline_deduplicates_and_loads_only_changed_rows(test_settings):
    payloads = {
        "players": player_stats_payload(
            [
                player_stats_row("p1", known_as="Player One", goals=3),
                player_stats_row("p1", known_as="Player One", goals=3),
                player_stats_row(
                    "p2",
                    known_as="Player Two",
                    first_name="Player",
                    last_name="Two",
                    goals=2,
                ),
            ]
        )
    }
    client = RoutingClient(payloads)
    t1 = datetime(2026, 12, 29, 10, 0, 0, tzinfo=UTC)

    first = run_pipeline("players", test_settings, client=client, now=t1)
    assert first["transformed_count"] == 2
    assert first["duplicate_rows_skipped"] == 1
    assert first["load"]["inserted"] == 4
    assert first["load"]["tables"] == {
        "players": {"inserted": 2, "updated": 0, "unchanged": 0},
        "player_stats": {"inserted": 2, "updated": 0, "unchanged": 0},
    }
    assert fetch_all_dicts(test_settings, "SELECT COUNT(*) AS c FROM players") == [
        {"c": 2}
    ]
    assert fetch_all_dicts(test_settings, "SELECT COUNT(*) AS c FROM player_stats") == [
        {"c": 2}
    ]

    t2 = t1 + timedelta(minutes=5)
    second = run_pipeline("players", test_settings, client=client, now=t2)
    assert second["load"]["inserted"] == 0
    assert second["load"]["updated"] == 0
    assert second["load"]["unchanged"] == 4

    # p1 goals change, p3 is new, p2 is omitted and must remain intact.
    payloads["players"] = player_stats_payload(
        [
            player_stats_row("p1", known_as="Player One", goals=4),
            player_stats_row("p3", known_as="Player Three", first_name="Player", last_name="Three", goals=1),
        ]
    )
    t3 = t2 + timedelta(minutes=5)
    third = run_pipeline("players", test_settings, client=client, now=t3)
    assert third["load"]["tables"] == {
        "players": {"inserted": 1, "updated": 0, "unchanged": 1},
        "player_stats": {"inserted": 1, "updated": 1, "unchanged": 0},
    }
    assert third["load"]["inserted"] == 2
    assert third["load"]["updated"] == 1
    assert third["load"]["unchanged"] == 1

    stats = fetch_all_dicts(
        test_settings,
        "SELECT player_id, goals FROM player_stats ORDER BY player_id",
    )
    assert stats == [
        {"player_id": "p1", "goals": 4},
        {"player_id": "p2", "goals": 2},
        {"player_id": "p3", "goals": 1},
    ]
    watermark = _watermark(test_settings, "players")
    assert watermark.watermark_utc == _naive(t3)
    assert watermark.last_run_id == third["run_id"]


def test_player_pipeline_keeps_team_snapshot_per_season_after_transfer(
    test_settings,
):
    payloads = {
        "players": player_stats_payload(
            [
                player_stats_row(
                    "p_transfer",
                    known_as="Transferred Player",
                    team_id="tem_arsenal",
                    team_name="Arsenal",
                    team_short_name="ARS",
                    season_id="csn_season_a",
                    season="2026-27",
                    goals=5,
                )
            ]
        )
    }
    client = RoutingClient(payloads)
    t1 = datetime(2026, 12, 29, 10, 0, 0, tzinfo=UTC)

    first = run_pipeline("players", test_settings, client=client, now=t1)
    assert first["load"]["inserted"] == 2

    # The same player is now at a different club in the next season.
    payloads["players"] = player_stats_payload(
        [
            player_stats_row(
                "p_transfer",
                known_as="Transferred Player",
                team_id="tem_manutd",
                team_name="Man Utd",
                team_short_name="MUN",
                season_id="csn_season_b",
                season="2027-28",
                goals=2,
            )
        ]
    )
    t2 = t1 + timedelta(days=365)
    second = run_pipeline("players", test_settings, client=client, now=t2)
    assert second["load"]["tables"] == {
        "players": {"inserted": 0, "updated": 1, "unchanged": 0},
        "player_stats": {"inserted": 1, "updated": 0, "unchanged": 0},
    }

    # The dimension holds the current club, while each season snapshot keeps
    # the club the player represented in that season.
    assert fetch_all_dicts(
        test_settings,
        """
        SELECT team_id, team_name, team_short_name
        FROM players
        WHERE player_id = 'p_transfer'
        """,
    ) == [
        {
            "team_id": "tem_manutd",
            "team_name": "Man Utd",
            "team_short_name": "MUN",
        }
    ]
    assert fetch_all_dicts(
        test_settings,
        """
        SELECT season, team_id, team_name, team_short_name
        FROM player_stats
        WHERE player_id = 'p_transfer'
        ORDER BY season
        """,
    ) == [
        {
            "season": "2026-27",
            "team_id": "tem_arsenal",
            "team_name": "Arsenal",
            "team_short_name": "ARS",
        },
        {
            "season": "2027-28",
            "team_id": "tem_manutd",
            "team_name": "Man Utd",
            "team_short_name": "MUN",
        },
    ]
    assert fetch_all_dicts(
        test_settings,
        """
        SELECT season, team_id, team_name, team_short_name
        FROM gold_player_stats
        WHERE player_id = 'p_transfer'
        ORDER BY season
        """,
    ) == [
        {
            "season": "2026-27",
            "team_id": "tem_arsenal",
            "team_name": "Arsenal",
            "team_short_name": "ARS",
        },
        {
            "season": "2027-28",
            "team_id": "tem_manutd",
            "team_name": "Man Utd",
            "team_short_name": "MUN",
        },
    ]

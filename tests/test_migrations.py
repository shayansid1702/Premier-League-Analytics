"""Migration runner and schema tests for phases 2 and 3."""

from __future__ import annotations

from pathlib import Path

import mysql.connector

from pipeline.db import fetch_all_dicts
from pipeline.migrations import apply_migrations, split_sql_statements


def test_migration_is_recorded_and_idempotent(test_settings):
    # The fixture already applied pending migrations.
    assert apply_migrations(test_settings) == []

    records = fetch_all_dicts(
        test_settings,
        "SELECT version, name FROM schema_migrations ORDER BY version",
    )
    assert [(row["version"], row["name"]) for row in records] == [
        ("001_phase2_incremental", "001_phase2_incremental.sql"),
        ("002_phase3_data_quality", "002_phase3_data_quality.sql"),
        ("003_player_season_team", "003_player_season_team.sql"),
    ]

    standings_columns = {
        row["COLUMN_NAME"]
        for row in fetch_all_dicts(
            test_settings,
            """
            SELECT COLUMN_NAME
            FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'standings'
            """,
            (test_settings.db_name,),
        )
    }
    assert {"competition_season_id", "season"}.issubset(standings_columns)

    player_stats_columns = {
        row["COLUMN_NAME"]
        for row in fetch_all_dicts(
            test_settings,
            """
            SELECT COLUMN_NAME
            FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'player_stats'
            """,
            (test_settings.db_name,),
        )
    }
    assert {"team_id", "team_name", "team_short_name"}.issubset(
        player_stats_columns
    )

    primary_key_columns = fetch_all_dicts(
        test_settings,
        """
        SELECT COLUMN_NAME
        FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = %s
          AND TABLE_NAME = 'standings'
          AND INDEX_NAME = 'PRIMARY'
        ORDER BY SEQ_IN_INDEX
        """,
        (test_settings.db_name,),
    )
    assert [row["COLUMN_NAME"] for row in primary_key_columns] == [
        "team_id",
        "competition_season_id",
    ]

    tables = {
        row["TABLE_NAME"]
        for row in fetch_all_dicts(
            test_settings,
            """
            SELECT TABLE_NAME
            FROM information_schema.TABLES
            WHERE TABLE_SCHEMA = %s
            """,
            (test_settings.db_name,),
        )
    }
    assert "etl_watermarks" in tables
    assert "etl_run_logs" in tables
    assert "data_quality_logs" in tables
    assert "schema_migrations" in tables

    quality_columns = {
        row["COLUMN_NAME"]
        for row in fetch_all_dicts(
            test_settings,
            """
            SELECT COLUMN_NAME
            FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'data_quality_logs'
            """,
            (test_settings.db_name,),
        )
    }
    assert {
        "run_id",
        "rule_name",
        "severity",
        "outcome",
        "record_key",
        "raw_payload",
    }.issubset(quality_columns)

    run_columns = {
        row["COLUMN_NAME"]
        for row in fetch_all_dicts(
            test_settings,
            """
            SELECT COLUMN_NAME
            FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'etl_run_logs'
            """,
            (test_settings.db_name,),
        )
    }
    assert {
        "run_id",
        "pipeline_name",
        "status",
        "started_at",
        "finished_at",
        "rejected_count",
        "critical_count",
        "warning_count",
        "error_message",
    }.issubset(run_columns)

    gold_columns = [
        row["COLUMN_NAME"]
        for row in fetch_all_dicts(
            test_settings,
            """
            SELECT COLUMN_NAME
            FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'gold_standings'
            ORDER BY ORDINAL_POSITION
            """,
            (test_settings.db_name,),
        )
    ]
    assert gold_columns[:3] == ["team_id", "competition_season_id", "season"]

    player_view_columns = {
        row["COLUMN_NAME"]
        for row in fetch_all_dicts(
            test_settings,
            """
            SELECT COLUMN_NAME
            FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'gold_player_stats'
            """,
            (test_settings.db_name,),
        )
    }
    assert {"team_id", "team_name", "team_short_name"}.issubset(
        player_view_columns
    )


def test_fresh_baseline_schema_already_has_latest_shape(unmigrated_settings):
    standings_columns = {
        row["COLUMN_NAME"]
        for row in fetch_all_dicts(
            unmigrated_settings,
            """
            SELECT COLUMN_NAME
            FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'standings'
            """,
            (unmigrated_settings.db_name,),
        )
    }
    assert {"competition_season_id", "season"}.issubset(standings_columns)

    primary_key_columns = fetch_all_dicts(
        unmigrated_settings,
        """
        SELECT COLUMN_NAME
        FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = %s
          AND TABLE_NAME = 'standings'
          AND INDEX_NAME = 'PRIMARY'
        ORDER BY SEQ_IN_INDEX
        """,
        (unmigrated_settings.db_name,),
    )
    assert [row["COLUMN_NAME"] for row in primary_key_columns] == [
        "team_id",
        "competition_season_id",
    ]

    # Folding the migrations into the baseline still records them so checksum
    # verification and future migrations remain consistent.
    assert apply_migrations(unmigrated_settings) == [
        "001_phase2_incremental",
        "002_phase3_data_quality",
        "003_player_season_team",
    ]
    assert apply_migrations(unmigrated_settings) == []


def test_migration_backfills_existing_standings_without_losing_rows(
    legacy_settings,
):
    connection = mysql.connector.connect(**legacy_settings.db_config())
    cursor = connection.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO standings (
                position, team_id, team_name, short_name, played, won, drawn,
                lost, goals_for, goals_against, goal_difference, points, form
            ) VALUES (1, 'tem_legacy', 'Legacy FC', 'LEG', 17, 11, 5, 1, 29, 15, 14, 38, 'W-W-D-D-W')
            """
        )
        cursor.execute(
            """
            INSERT INTO players (
                player_id, known_as, first_name, last_name, team_id,
                team_name, team_short_name
            ) VALUES ('ply_legacy', 'Legacy', 'Legacy', 'Player', 'tem_legacy', 'Legacy FC', 'LEG')
            """
        )
        cursor.execute(
            """
            INSERT INTO player_stats (
                player_id, competition_season_id, team_id, season, goals
            ) VALUES ('ply_legacy', 'csn_prev', 'tem_legacy', '2025-26', 4)
            """
        )
        connection.commit()
    finally:
        cursor.close()
        connection.close()

    applied = apply_migrations(legacy_settings)
    assert applied == [
        "001_phase2_incremental",
        "002_phase3_data_quality",
        "003_player_season_team",
    ]

    player_team_rows = fetch_all_dicts(
        legacy_settings,
        """
        SELECT team_id, team_name, team_short_name
        FROM player_stats
        WHERE player_id = 'ply_legacy'
        """,
    )
    assert player_team_rows == [
        {
            "team_id": "tem_legacy",
            "team_name": "Legacy FC",
            "team_short_name": "LEG",
        }
    ]
    view_player_rows = fetch_all_dicts(
        legacy_settings,
        """
        SELECT season, team_id, team_name, team_short_name
        FROM gold_player_stats
        WHERE player_id = 'ply_legacy'
        """,
    )
    assert view_player_rows == [
        {
            "season": "2025-26",
            "team_id": "tem_legacy",
            "team_name": "Legacy FC",
            "team_short_name": "LEG",
        }
    ]

    rows = fetch_all_dicts(
        legacy_settings,
        "SELECT team_id, competition_season_id, season, points FROM standings",
    )
    assert rows == [
        {
            "team_id": "tem_legacy",
            "competition_season_id": "csn_prev",
            "season": "2025-26",
            "points": 38,
        }
    ]

    view_rows = fetch_all_dicts(
        legacy_settings,
        "SELECT team_id, competition_season_id, season, points FROM gold_standings",
    )
    assert view_rows == rows

    # The same team can now legitimately have a row in another season.
    connection = mysql.connector.connect(**legacy_settings.db_config())
    cursor = connection.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO standings (
                position, team_id, competition_season_id, season, team_name,
                short_name, played, won, drawn, lost, goals_for, goals_against,
                goal_difference, points, form
            ) VALUES (2, 'tem_legacy', 'csn_next', '2026-27', 'Legacy FC', 'LEG',
                      1, 0, 1, 0, 1, 1, 0, 1, 'D')
            """
        )
        connection.commit()
    finally:
        cursor.close()
        connection.close()

    seasons = fetch_all_dicts(
        legacy_settings,
        "SELECT season FROM standings WHERE team_id = 'tem_legacy' ORDER BY season",
    )
    assert [row["season"] for row in seasons] == ["2025-26", "2026-27"]


def test_rollback_script_restores_phase1_schema(test_settings):
    rollback_path = (
        Path(__file__).resolve().parents[1]
        / "db"
        / "migrations"
        / "rollback"
        / "001_phase2_incremental_down.sql"
    )
    statements = split_sql_statements(rollback_path.read_text(encoding="utf-8"))
    connection = mysql.connector.connect(**test_settings.db_config())
    cursor = connection.cursor()
    try:
        for statement in statements:
            cursor.execute(statement)
            if cursor.with_rows:
                cursor.fetchall()
        connection.commit()
    finally:
        cursor.close()
        connection.close()

    standings_columns = {
        row["COLUMN_NAME"]
        for row in fetch_all_dicts(
            test_settings,
            """
            SELECT COLUMN_NAME
            FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'standings'
            """,
            (test_settings.db_name,),
        )
    }
    assert "competition_season_id" not in standings_columns
    assert "season" not in standings_columns

    primary_key_columns = fetch_all_dicts(
        test_settings,
        """
        SELECT COLUMN_NAME
        FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = %s
          AND TABLE_NAME = 'standings'
          AND INDEX_NAME = 'PRIMARY'
        ORDER BY SEQ_IN_INDEX
        """,
        (test_settings.db_name,),
    )
    assert [row["COLUMN_NAME"] for row in primary_key_columns] == ["team_id"]

    tables = {
        row["TABLE_NAME"]
        for row in fetch_all_dicts(
            test_settings,
            """
            SELECT TABLE_NAME
            FROM information_schema.TABLES
            WHERE TABLE_SCHEMA = %s
            """,
            (test_settings.db_name,),
        )
    }
    assert "etl_watermarks" not in tables
    # Later migrations remain recorded because only 001 was rolled back.
    assert fetch_all_dicts(
        test_settings, "SELECT version FROM schema_migrations ORDER BY version"
    ) == [
        {"version": "002_phase3_data_quality"},
        {"version": "003_player_season_team"},
    ]


def test_phase3_rollback_removes_logging_tables(test_settings):
    rollback_path = (
        Path(__file__).resolve().parents[1]
        / "db"
        / "migrations"
        / "rollback"
        / "002_phase3_data_quality_down.sql"
    )
    statements = split_sql_statements(rollback_path.read_text(encoding="utf-8"))
    connection = mysql.connector.connect(**test_settings.db_config())
    cursor = connection.cursor()
    try:
        for statement in statements:
            cursor.execute(statement)
            if cursor.with_rows:
                cursor.fetchall()
        connection.commit()
    finally:
        cursor.close()
        connection.close()

    tables = {
        row["TABLE_NAME"]
        for row in fetch_all_dicts(
            test_settings,
            """
            SELECT TABLE_NAME
            FROM information_schema.TABLES
            WHERE TABLE_SCHEMA = %s
            """,
            (test_settings.db_name,),
        )
    }
    assert "etl_run_logs" not in tables
    assert "data_quality_logs" not in tables
    assert "etl_watermarks" in tables
    assert fetch_all_dicts(
        test_settings, "SELECT version FROM schema_migrations ORDER BY version"
    ) == [
        {"version": "001_phase2_incremental"},
        {"version": "003_player_season_team"},
    ]


def test_phase6_rollback_removes_player_team_snapshot(test_settings):
    rollback_path = (
        Path(__file__).resolve().parents[1]
        / "db"
        / "migrations"
        / "rollback"
        / "003_player_season_team_down.sql"
    )
    statements = split_sql_statements(rollback_path.read_text(encoding="utf-8"))
    connection = mysql.connector.connect(**test_settings.db_config())
    cursor = connection.cursor()
    try:
        for statement in statements:
            cursor.execute(statement)
            if cursor.with_rows:
                cursor.fetchall()
        connection.commit()
    finally:
        cursor.close()
        connection.close()

    player_stats_columns = {
        row["COLUMN_NAME"]
        for row in fetch_all_dicts(
            test_settings,
            """
            SELECT COLUMN_NAME
            FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'player_stats'
            """,
            (test_settings.db_name,),
        )
    }
    assert "team_name" not in player_stats_columns
    assert "team_short_name" not in player_stats_columns

    view_columns = {
        row["COLUMN_NAME"]
        for row in fetch_all_dicts(
            test_settings,
            """
            SELECT COLUMN_NAME
            FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'gold_player_stats'
            """,
            (test_settings.db_name,),
        )
    }
    assert {"team_id", "team_name", "team_short_name"}.issubset(view_columns)

    assert fetch_all_dicts(
        test_settings, "SELECT version FROM schema_migrations ORDER BY version"
    ) == [
        {"version": "001_phase2_incremental"},
        {"version": "002_phase3_data_quality"},
    ]

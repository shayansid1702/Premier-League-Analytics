"""Phase 3 integration tests for validation persistence and run logging."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from pipeline import artifacts, run_logging
from pipeline.db import db_transaction, fetch_all_dicts
from pipeline.runner import run_pipeline
from pipeline.validation import ValidationError, ValidationIssue
from pipeline.watermarks import get_watermark
from tests.fakes import (
    RoutingClient,
    fixture_row,
    fixtures_payload,
    player_stats_payload,
    player_stats_row,
    standings_payload,
    standings_row,
)

UTC = timezone.utc


def _rows(settings, query, params=()):
    return fetch_all_dicts(settings, query, params)


def _watermark(settings, pipeline: str):
    with db_transaction(settings) as (_, cursor):
        return get_watermark(cursor, pipeline)


def test_invalid_records_are_rejected_before_loading_valid_rows(test_settings):
    client = RoutingClient(
        {
            "fixtures": fixtures_payload(
                [
                    fixture_row("f_valid", status="scheduled"),
                    fixture_row(
                        "f_bad_final",
                        status="final",
                        home_score=1,
                        away_score=None,
                    ),
                    fixture_row(
                        "f_bad_negative",
                        status="final",
                        home_score=-1,
                        away_score=0,
                    ),
                ]
            )
        }
    )
    t1 = datetime(2026, 12, 30, 10, 0, 0, tzinfo=UTC)
    manifest = run_pipeline("fixtures", test_settings, client=client, now=t1)

    assert manifest["stage"] == "loaded"
    assert manifest["load"]["inserted"] == 1
    assert manifest["validation"]["accepted_count"] == 1
    assert manifest["validation"]["rejected_count"] == 2
    assert manifest["validation"]["critical_count"] >= 2
    rejected_path = manifest["rejected_path"]
    assert rejected_path is not None
    rejected_file = test_settings.data_dir / rejected_path
    assert rejected_file.exists()
    rejected_payload = json.loads(rejected_file.read_text(encoding="utf-8"))
    assert {record["record_key"] for record in rejected_payload} == {
        "fixture:f_bad_final",
        "fixture:f_bad_negative",
    }

    assert _rows(
        test_settings,
        "SELECT fixture_id, status, home_score, away_score FROM fixtures ORDER BY fixture_id",
    ) == [
        {
            "fixture_id": "f_valid",
            "status": "scheduled",
            "home_score": None,
            "away_score": None,
        }
    ]
    assert _rows(
        test_settings, "SELECT COUNT(*) AS c FROM gold_fixtures"
    ) == [{"c": 1}]

    run_logs = _rows(
        test_settings,
        "SELECT * FROM etl_run_logs WHERE run_id = %s",
        (manifest["run_id"],),
    )
    assert len(run_logs) == 1
    run_log = run_logs[0]
    assert run_log["pipeline_name"] == "fixtures"
    assert run_log["status"] == "success"
    assert run_log["current_stage"] == "load"
    assert run_log["accepted_count"] == 1
    assert run_log["rejected_count"] == 2
    assert run_log["critical_count"] == manifest["validation"]["critical_count"]
    assert run_log["warning_count"] == manifest["validation"]["warning_count"]
    assert run_log["inserted_count"] == 1
    assert run_log["finished_at"] is not None
    assert run_log["error_message"] is None

    quality_logs = _rows(
        test_settings,
        """
        SELECT record_key, rule_name, severity, outcome, raw_payload
        FROM data_quality_logs
        WHERE run_id = %s
        ORDER BY id
        """,
        (manifest["run_id"],),
    )
    assert len(quality_logs) >= 2
    assert all(row["severity"] == "critical" for row in quality_logs)
    assert all(row["outcome"] == "rejected" for row in quality_logs)
    assert {row["record_key"] for row in quality_logs} == {
        "fixture:f_bad_final",
        "fixture:f_bad_negative",
    }
    assert any(
        row["rule_name"] == "fixtures.final_missing_score"
        for row in quality_logs
    )
    raw_values = [
        row["raw_payload"] if isinstance(row["raw_payload"], dict)
        else json.loads(row["raw_payload"])
        for row in quality_logs
    ]
    assert {value["fixture_id"] for value in raw_values} == {
        "f_bad_final",
        "f_bad_negative",
    }
    assert _watermark(test_settings, "fixtures").last_run_id == manifest["run_id"]


def test_all_critical_rows_abort_load_and_do_not_reach_gold(test_settings):
    client = RoutingClient(
        {
            "fixtures": fixtures_payload(
                [
                    fixture_row(
                        "f_bad",
                        status="final",
                        home_score=None,
                        away_score=None,
                    )
                ]
            )
        }
    )
    t1 = datetime(2026, 12, 30, 10, 5, 0, tzinfo=UTC)

    with pytest.raises(ValidationError, match="All 1 row"):
        run_pipeline("fixtures", test_settings, client=client, now=t1)

    assert _rows(test_settings, "SELECT COUNT(*) AS c FROM fixtures") == [
        {"c": 0}
    ]
    assert _rows(test_settings, "SELECT COUNT(*) AS c FROM gold_fixtures") == [
        {"c": 0}
    ]
    assert _watermark(test_settings, "fixtures") is None

    run_logs = _rows(
        test_settings,
        """
        SELECT * FROM etl_run_logs
        WHERE pipeline_name = 'fixtures'
        ORDER BY started_at DESC
        LIMIT 1
        """,
    )
    assert len(run_logs) == 1
    run_log = run_logs[0]
    assert run_log["status"] == "failed"
    assert run_log["current_stage"] == "load"
    assert run_log["accepted_count"] == 0
    assert run_log["rejected_count"] == 1
    assert run_log["critical_count"] >= 1
    assert run_log["finished_at"] is not None
    assert "All 1 row(s) failed critical validation" in run_log["error_message"]

    quality_logs = _rows(
        test_settings,
        """
        SELECT rule_name, severity, outcome
        FROM data_quality_logs
        WHERE run_id = %s
        ORDER BY id
        """,
        (run_log["run_id"],),
    )
    assert any(
        row["rule_name"] == "fixtures.final_missing_score"
        and row["severity"] == "critical"
        and row["outcome"] == "rejected"
        for row in quality_logs
    )
    assert any(
        row["rule_name"] == "validation.all_rows_rejected"
        and row["severity"] == "critical"
        and row["outcome"] == "failed"
        for row in quality_logs
    )


def test_warning_is_logged_and_row_is_loaded(test_settings):
    client = RoutingClient(
        {
            "fixtures": fixtures_payload(
                [
                    fixture_row(
                        "f_warn",
                        status="scheduled",
                        home_score=2,
                        away_score=1,
                    )
                ]
            )
        }
    )
    t1 = datetime(2026, 12, 30, 10, 10, 0, tzinfo=UTC)
    manifest = run_pipeline("fixtures", test_settings, client=client, now=t1)

    assert manifest["validation"]["accepted_count"] == 1
    assert manifest["validation"]["rejected_count"] == 0
    assert manifest["validation"]["warning_count"] == 1
    assert manifest["validation"]["critical_count"] == 0
    assert _rows(
        test_settings,
        "SELECT fixture_id, home_score, away_score FROM fixtures",
    ) == [{"fixture_id": "f_warn", "home_score": 2, "away_score": 1}]

    quality_logs = _rows(
        test_settings,
        """
        SELECT rule_name, severity, outcome
        FROM data_quality_logs
        WHERE run_id = %s
        """,
        (manifest["run_id"],),
    )
    assert quality_logs == [
        {
            "rule_name": "fixtures.score_on_unfinished_match",
            "severity": "warning",
            "outcome": "warning",
        }
    ]
    run_log = _rows(
        test_settings,
        "SELECT status, warning_count, critical_count FROM etl_run_logs WHERE run_id = %s",
        (manifest["run_id"],),
    )[0]
    assert run_log == {
        "status": "success",
        "warning_count": 1,
        "critical_count": 0,
    }


def test_unfinished_fixture_with_null_scores_loads_cleanly(test_settings):
    client = RoutingClient(
        {
            "fixtures": fixtures_payload(
                [
                    fixture_row(
                        "f_unfinished",
                        status="scheduled",
                        home_score=None,
                        away_score=None,
                    )
                ]
            )
        }
    )
    t1 = datetime(2026, 12, 30, 10, 15, 0, tzinfo=UTC)
    manifest = run_pipeline("fixtures", test_settings, client=client, now=t1)

    assert manifest["load"]["inserted"] == 1
    assert manifest["validation"] == {
        "accepted_count": 1,
        "rejected_count": 0,
        "critical_count": 0,
        "warning_count": 0,
        "fatal_error_count": 0,
        "rejected_path": None,
    }
    assert _rows(
        test_settings,
        "SELECT fixture_id, status, home_score, away_score FROM fixtures",
    ) == [
        {
            "fixture_id": "f_unfinished",
            "status": "scheduled",
            "home_score": None,
            "away_score": None,
        }
    ]
    assert _rows(
        test_settings,
        "SELECT COUNT(*) AS c FROM data_quality_logs WHERE run_id = %s",
        (manifest["run_id"],),
    ) == [{"c": 0}]
    run_log = _rows(
        test_settings,
        "SELECT status, warning_count, critical_count FROM etl_run_logs WHERE run_id = %s",
        (manifest["run_id"],),
    )[0]
    assert run_log == {
        "status": "success",
        "warning_count": 0,
        "critical_count": 0,
    }


def test_every_pipeline_run_records_execution_status(test_settings):
    client = RoutingClient(
        {
            "fixtures": fixtures_payload(
                [fixture_row("f1", status="scheduled")]
            ),
            "standings": standings_payload(
                [standings_row("tem_1", position=1)]
            ),
            "players": player_stats_payload(
                [player_stats_row("p1")]
            ),
        }
    )
    base = datetime(2026, 12, 30, 11, 0, 0, tzinfo=UTC)
    manifests = []
    for offset, pipeline in enumerate(["fixtures", "standings", "players"]):
        manifests.append(
            run_pipeline(
                pipeline,
                test_settings,
                client=client,
                now=base.replace(minute=offset),
            )
        )

    run_logs = _rows(
        test_settings,
        """
        SELECT run_id, pipeline_name, status, current_stage,
               extracted_count, transformed_count, accepted_count,
               rejected_count, critical_count, warning_count,
               inserted_count, finished_at, error_message
        FROM etl_run_logs
        ORDER BY started_at, run_id
        """,
    )
    assert len(run_logs) == 3
    assert {row["pipeline_name"] for row in run_logs} == {
        "fixtures",
        "standings",
        "players",
    }
    for run_log in run_logs:
        assert run_log["status"] == "success"
        assert run_log["current_stage"] == "load"
        assert run_log["extracted_count"] > 0
        assert run_log["transformed_count"] > 0
        assert run_log["accepted_count"] > 0
        assert run_log["rejected_count"] == 0
        assert run_log["critical_count"] == 0
        assert run_log["warning_count"] == 0
        assert run_log["inserted_count"] > 0
        assert run_log["finished_at"] is not None
        assert run_log["error_message"] is None
    assert {log["run_id"] for log in run_logs} == {
        manifest["run_id"] for manifest in manifests
    }
    assert _rows(
        test_settings, "SELECT COUNT(*) AS c FROM data_quality_logs"
    ) == [{"c": 0}]


def test_quality_inspection_sql_scripts_execute_and_return_rows(test_settings):
    now = datetime(2026, 12, 30, 12, 0, 0, tzinfo=UTC)
    run_logging.start_run(
        test_settings,
        "run_quality_query_test",
        "fixtures",
        started_at=now,
        stage="load",
    )
    run_logging.record_quality_issues(
        test_settings,
        "run_quality_query_test",
        "fixtures",
        [
            ValidationIssue(
                rule_name="fixtures.missing_score",
                severity="critical",
                outcome="rejected",
                message="missing score",
                target_table="fixtures",
                record_key="fixture:f1",
                raw_payload={"fixture_id": "f1"},
            )
        ],
    )
    run_logging.mark_run_failed(
        test_settings,
        "run_quality_query_test",
        "fixtures",
        "validation failed",
        stage="load",
        summary={
            "accepted_count": 0,
            "rejected_count": 1,
            "critical_count": 1,
            "warning_count": 0,
        },
        started_at=now,
    )

    query_dir = (
        Path(__file__).resolve().parents[1] / "db" / "queries"
    )
    expected_files = [
        "inspect_etl_runs.sql",
        "inspect_quality_summary.sql",
        "inspect_rejected_records.sql",
        "inspect_critical_failures.sql",
    ]
    for filename in expected_files:
        sql = (query_dir / filename).read_text(encoding="utf-8")
        rows = _rows(test_settings, sql)
        assert rows, f"{filename} returned no rows for seeded failure data"

"""Unit tests for the reusable data-quality validation module."""

from __future__ import annotations

from pipeline.transformers import transform_payload
from pipeline.validation import (
    SEVERITY_CRITICAL,
    SEVERITY_WARNING,
    ValidationIssue,
    validate_rows,
)
from tests.fakes import (
    fixture_row,
    fixtures_payload,
    player_stats_payload,
    player_stats_row,
    standings_payload,
    standings_row,
)


def _rules(issues):
    return {issue.rule_name for issue in issues}


def _transformed(pipeline: str, rows: list[dict]) -> list[dict]:
    if pipeline == "fixtures":
        payload = fixtures_payload(rows)
    elif pipeline == "standings":
        payload = standings_payload(rows)
    elif pipeline == "players":
        payload = player_stats_payload(rows)
    else:
        raise AssertionError(f"Unexpected pipeline: {pipeline}")
    return transform_payload(pipeline, payload).rows


def test_valid_unfinished_fixtures_accept_null_scores():
    rows = _transformed(
        "fixtures",
        [
            fixture_row("f_scheduled", status="scheduled"),
            fixture_row("f_live", status="live"),
        ],
    )
    result = validate_rows("fixtures", rows)

    assert result.accepted_count == 2
    assert result.rejected_count == 0
    assert result.issues == []
    assert result.has_fatal_errors is False


def test_invalid_fixture_records_are_classified_and_rejected():
    rows = _transformed(
        "fixtures",
        [
            fixture_row(
                "f_valid",
                status="final",
                home_score=1,
                away_score=0,
            ),
            fixture_row(
                "f_final_missing",
                status="final",
                home_score=None,
                away_score=None,
            ),
            fixture_row(
                "f_half_score",
                status="scheduled",
                home_score=1,
                away_score=None,
            ),
            fixture_row(
                "f_negative",
                status="final",
                home_score=-1,
                away_score=0,
            ),
            fixture_row(
                "f_same_team",
                status="scheduled",
                away_id="tem_home",
            ),
        ],
    )
    result = validate_rows("fixtures", rows)

    assert result.accepted_count == 1
    assert result.rejected_count == 4
    assert result.has_fatal_errors is False
    assert {record.record_key for record in result.rejected_records} == {
        "fixture:f_final_missing",
        "fixture:f_half_score",
        "fixture:f_negative",
        "fixture:f_same_team",
    }
    rules = _rules(result.issues)
    assert "fixtures.final_missing_score" in rules
    assert "fixtures.incomplete_score_pair" in rules
    assert "fixtures.negative_home_score" in rules
    assert "fixtures.same_team" in rules
    assert result.critical_count >= 4
    assert all(
        issue.severity == SEVERITY_CRITICAL
        for issue in result.issues
        if issue.outcome == "rejected"
    )


def test_warnings_are_logged_and_rows_still_accepted():
    fixture = _transformed(
        "fixtures",
        [
            fixture_row(
                "f_warn", status="scheduled", home_score=2, away_score=1
            )
        ],
    )
    standing = _transformed(
        "standings", [standings_row("tem_warn", points=99)]
    )
    player = _transformed(
        "players", [player_stats_row("p_warn", starts=11, appearances=10)]
    )

    fixture_result = validate_rows("fixtures", fixture)
    standings_result = validate_rows("standings", standing)
    player_result = validate_rows("players", player)

    assert fixture_result.accepted_count == 1
    assert fixture_result.rejected_count == 0
    assert "fixtures.score_on_unfinished_match" in _rules(fixture_result.issues)
    assert fixture_result.warning_count == 1

    assert standings_result.accepted_count == 1
    assert "standings.points_mismatch" in _rules(standings_result.issues)
    assert all(
        issue.severity == SEVERITY_WARNING
        for issue in standings_result.issues
    )

    assert player_result.accepted_count == 1
    assert (
        "players.starts_exceed_appearances" in _rules(player_result.issues)
    )
    assert all(
        issue.severity == SEVERITY_WARNING for issue in player_result.issues
    )


def test_invalid_standings_and_players_are_rejected():
    standings_rows = _transformed(
        "standings",
        [
            standings_row("tem_ok"),
            standings_row("tem_neg", points=-1),
            standings_row("tem_missing"),
        ],
    )
    standings_rows[2]["team_id"] = None
    standings = validate_rows("standings", standings_rows)
    assert standings.accepted_count == 1
    assert standings.rejected_count == 2
    assert "standings.negative_points" in _rules(standings.issues)
    assert "standings.missing_team_id" in _rules(standings.issues)

    player_rows = _transformed(
        "players",
        [
            player_stats_row("p_ok"),
            player_stats_row("p_neg", goals=-2),
            player_stats_row("p_xg", xg=-0.5),
            player_stats_row("p_missing"),
        ],
    )
    player_rows[3]["player_id"] = None
    players = validate_rows("players", player_rows)
    assert players.accepted_count == 1
    assert players.rejected_count == 3
    assert "players.negative_goals" in _rules(players.issues)
    assert "players.negative_xg" in _rules(players.issues)
    assert "players.missing_player_id" in _rules(players.issues)


def test_duplicate_fixture_ids_are_critical_rejections():
    first = _transformed(
        "fixtures", [fixture_row("f_dup", status="scheduled")]
    )[0]
    second = dict(first)
    second.update(
        {"status": "final", "home_score": 1, "away_score": 0}
    )
    valid = _transformed(
        "fixtures", [fixture_row("f_ok", status="scheduled")]
    )[0]
    result = validate_rows("fixtures", [first, second, valid])
    assert result.accepted_count == 1
    assert result.rejected_count == 2
    assert result.has_fatal_errors is False
    assert {record.record_key for record in result.rejected_records} == {
        "fixture:f_dup"
    }
    duplicate_issues = [
        issue for issue in result.issues if issue.rule_name == "fixtures.duplicate_key"
    ]
    assert len(duplicate_issues) == 2
    assert all(
        issue.severity == SEVERITY_CRITICAL and issue.outcome == "rejected"
        for issue in duplicate_issues
    )


def test_duplicate_player_season_records_are_critical_rejections():
    first = _transformed(
        "players", [player_stats_row("p_dup", goals=1)]
    )[0]
    second = dict(first)
    second["goals"] = 2
    valid = _transformed(
        "players", [player_stats_row("p_ok", goals=1)]
    )[0]

    result = validate_rows("players", [first, second, valid])

    assert result.accepted_count == 1
    assert result.rejected_count == 2
    assert {record.record_key for record in result.rejected_records} == {
        "player_stats:p_dup@csn_test"
    }
    duplicate_issues = [
        issue for issue in result.issues if issue.rule_name == "players.duplicate_key"
    ]
    assert len(duplicate_issues) == 2
    assert all(issue.severity == SEVERITY_CRITICAL for issue in duplicate_issues)


def test_invalid_league_positions_and_match_scores_are_rejected():
    standings_rows = _transformed(
        "standings",
        [
            standings_row("tem_ok", position=1),
            standings_row("tem_zero", position=0),
            standings_row("tem_too_high", position=21),
        ],
    )
    fractional = _transformed(
        "standings", [standings_row("tem_fractional", position=2)]
    )[0]
    fractional["position"] = 1.5
    standings = validate_rows("standings", [*standings_rows, fractional])

    assert standings.accepted_count == 1
    assert standings.rejected_count == 3
    assert "standings.invalid_position" in _rules(standings.issues)

    valid_fixture = _transformed(
        "fixtures",
        [fixture_row("f_ok", status="final", home_score=1, away_score=0)],
    )[0]
    fractional_fixture = _transformed(
        "fixtures",
        [fixture_row("f_fraction", status="final", home_score=1, away_score=0)],
    )[0]
    fractional_fixture["home_score"] = 1.5
    fixtures = validate_rows("fixtures", [valid_fixture, fractional_fixture])
    assert fixtures.accepted_count == 1
    assert fixtures.rejected_count == 1
    assert "fixtures.invalid_home_score" in _rules(fixtures.issues)


def test_missing_player_team_id_is_rejected():
    rows = _transformed(
        "players",
        [
            player_stats_row("p_ok"),
            player_stats_row("p_no_team"),
        ],
    )
    rows[1]["team_id"] = None
    result = validate_rows("players", rows)
    assert result.accepted_count == 1
    assert result.rejected_count == 1
    assert "players.missing_team_id" in _rules(result.issues)
    assert all(
        issue.severity == SEVERITY_CRITICAL
        for issue in result.issues
        if issue.rule_name == "players.missing_team_id"
    )


def test_incomplete_pagination_is_a_fatal_validation_failure():
    rows = _transformed(
        "fixtures", [fixture_row("f_ok", status="scheduled")]
    )
    result = validate_rows(
        "fixtures",
        rows,
        pagination={"has_more": True, "next_cursor": "next", "pages": 1},
    )
    assert result.has_fatal_errors is True
    assert result.fatal_issues[0].rule_name == "fixtures.incomplete_pagination"
    assert result.fatal_issues[0].severity == SEVERITY_CRITICAL

    complete = validate_rows(
        "fixtures",
        rows,
        pagination={
            "complete": True,
            "has_more": False,
            "next_cursor": None,
            "pages": 2,
        },
    )
    assert complete.has_fatal_errors is False


def test_all_rejected_rows_produce_dataset_fatal_error():
    rows = _transformed(
        "fixtures",
        [
            fixture_row(
                "f_bad",
                status="final",
                home_score=None,
                away_score=None,
            )
        ],
    )
    result = validate_rows("fixtures", rows)
    assert result.accepted_count == 0
    assert result.rejected_count == 1
    assert result.has_fatal_errors is True
    assert len(result.fatal_issues) == 1
    assert result.fatal_issues[0].rule_name == "validation.all_rows_rejected"
    assert result.fatal_issues[0].severity == SEVERITY_CRITICAL
    assert result.fatal_issues[0].outcome == "failed"


def test_empty_rows_are_not_a_fatal_validation_failure():
    result = validate_rows("fixtures", [])
    assert result.accepted_count == 0
    assert result.rejected_count == 0
    assert result.issues == []
    assert result.has_fatal_errors is False


def test_validation_issue_serialization_is_json_safe():
    issue = ValidationIssue(
        rule_name="fixtures.missing_score",
        severity="critical",
        outcome="rejected",
        message="missing score",
        target_table="fixtures",
        record_key="fixture:f1",
        raw_payload={"fixture_id": "f1", "score": None},
    )
    payload = issue.to_dict()
    assert payload["record_key"] == "fixture:f1"
    assert payload["raw_payload"]["fixture_id"] == "f1"

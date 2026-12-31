"""Reusable data-quality validation rules for transformed pipeline rows.

The validator is pure: it takes normalized rows, classifies issues as critical
or warning, rejects rows with critical record-level failures and reports
dataset-level fatal failures that should abort a load. Persistence is handled
by ``pipeline.run_logging``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation
from typing import Any, Callable

SEVERITY_CRITICAL = "critical"
SEVERITY_WARNING = "warning"

OUTCOME_WARNING = "warning"
OUTCOME_REJECTED = "rejected"
OUTCOME_FAILED = "failed"

PIPELINE_TARGET_TABLES = {
    "standings": "standings",
    "fixtures": "fixtures",
    "players": "player_stats",
}

KNOWN_FIXTURE_STATUSES = {
    "scheduled",
    "final",
    "live",
    "postponed",
    "cancelled",
    "abandoned",
    "suspended",
}

# The Premier League is a 20-club competition; valid table positions are
# positive integers in this range.
MAX_LEAGUE_POSITION = 20

PAGINATED_PIPELINES = {"fixtures", "players"}

STANDINGS_NONNEGATIVE_FIELDS = (
    "played",
    "won",
    "drawn",
    "lost",
    "goals_for",
    "goals_against",
    "points",
)

PLAYER_NONNEGATIVE_INT_FIELDS = (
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

PLAYER_NONNEGATIVE_DECIMAL_FIELDS = (
    "goals_per_90",
    "assists_per_90",
    "saves_per_90",
    "tackles_per_90",
    "recoveries_per_90",
    "clearances_blocks_interceptions_per_90",
    "xg",
    "xa",
    "xgc",
    "xg_per_90",
    "xa_per_90",
)


class ValidationError(ValueError):
    """Raised when a dataset-level critical validation failure aborts a load."""


@dataclass(frozen=True)
class ValidationIssue:
    rule_name: str
    severity: str
    outcome: str
    message: str
    target_table: str
    record_key: str | None = None
    raw_payload: dict[str, Any] | None = None
    fatal: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_name": self.rule_name,
            "severity": self.severity,
            "outcome": self.outcome,
            "message": self.message,
            "target_table": self.target_table,
            "record_key": self.record_key,
            "raw_payload": to_jsonable(self.raw_payload),
            "fatal": self.fatal,
        }


@dataclass(frozen=True)
class RejectedRecord:
    record_key: str | None
    row: dict[str, Any]
    issues: tuple[ValidationIssue, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "record_key": self.record_key,
            "row": to_jsonable(self.row),
            "issues": [issue.to_dict() for issue in self.issues],
        }


@dataclass(frozen=True)
class ValidationResult:
    accepted_rows: list[dict[str, Any]]
    rejected_records: list[RejectedRecord]
    issues: list[ValidationIssue]

    @property
    def accepted_count(self) -> int:
        return len(self.accepted_rows)

    @property
    def rejected_count(self) -> int:
        return len(self.rejected_records)

    @property
    def critical_count(self) -> int:
        return sum(1 for issue in self.issues if issue.severity == SEVERITY_CRITICAL)

    @property
    def warning_count(self) -> int:
        return sum(1 for issue in self.issues if issue.severity == SEVERITY_WARNING)

    @property
    def fatal_issues(self) -> list[ValidationIssue]:
        return [issue for issue in self.issues if issue.fatal]

    @property
    def has_fatal_errors(self) -> bool:
        return bool(self.fatal_issues)

    def to_summary(self) -> dict[str, Any]:
        return {
            "accepted_count": self.accepted_count,
            "rejected_count": self.rejected_count,
            "critical_count": self.critical_count,
            "warning_count": self.warning_count,
            "fatal_error_count": len(self.fatal_issues),
        }


def to_jsonable(value: Any) -> Any:
    """Convert datetimes/Decimals/etc. into JSON-serializable values."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, dict):
        return {str(key): to_jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [to_jsonable(item) for item in value]
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    return str(value)


def make_failure_issue(
    pipeline: str,
    rule_name: str,
    message: str,
    *,
    severity: str = SEVERITY_CRITICAL,
    fatal: bool = True,
) -> ValidationIssue:
    """Build a dataset/run-level issue for failures outside row validation."""
    return ValidationIssue(
        rule_name=rule_name,
        severity=severity,
        outcome=OUTCOME_FAILED,
        message=message,
        target_table=PIPELINE_TARGET_TABLES.get(pipeline, pipeline),
        fatal=fatal,
    )


def _is_blank(value: Any) -> bool:
    return value is None or (isinstance(value, str) and value.strip() == "")


def _decimal_or_none(value: Any) -> Decimal | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None
    if not number.is_finite():
        return None
    return number


def _record_key(pipeline: str, row: dict[str, Any]) -> str | None:
    if pipeline == "fixtures":
        fixture_id = row.get("fixture_id")
        return f"fixture:{fixture_id}" if not _is_blank(fixture_id) else None
    if pipeline == "standings":
        team_id = row.get("team_id")
        season_id = row.get("competition_season_id")
        if _is_blank(team_id) or _is_blank(season_id):
            return None
        return f"standings:{team_id}@{season_id}"
    if pipeline == "players":
        player_id = row.get("player_id")
        season_id = row.get("competition_season_id")
        if _is_blank(player_id) or _is_blank(season_id):
            return None
        return f"player_stats:{player_id}@{season_id}"
    return None


def _key_for_duplicate_check(pipeline: str, row: dict[str, Any]) -> str | None:
    if pipeline == "fixtures":
        value = row.get("fixture_id")
        return str(value) if not _is_blank(value) else None
    if pipeline == "standings":
        team_id = row.get("team_id")
        season_id = row.get("competition_season_id")
        if _is_blank(team_id) or _is_blank(season_id):
            return None
        return f"{team_id}@{season_id}"
    if pipeline == "players":
        player_id = row.get("player_id")
        season_id = row.get("competition_season_id")
        if _is_blank(player_id) or _is_blank(season_id):
            return None
        return f"{player_id}@{season_id}"
    return None


def _issue_factory(
    target_table: str,
    record_key: str | None,
    row: dict[str, Any] | None,
) -> Callable[..., ValidationIssue]:
    def make(
        rule_name: str,
        severity: str,
        outcome: str,
        message: str,
        *,
        fatal: bool = False,
    ) -> ValidationIssue:
        return ValidationIssue(
            rule_name=rule_name,
            severity=severity,
            outcome=outcome,
            message=message,
            target_table=target_table,
            record_key=record_key,
            raw_payload=row,
            fatal=fatal,
        )

    return make


def _check_nonnegative_fields(
    row: dict[str, Any],
    fields: tuple[str, ...],
    pipeline: str,
    add: Callable[..., ValidationIssue],
    *,
    integer: bool = False,
) -> None:
    for field in fields:
        raw = row.get(field)
        if raw is None:
            continue
        parsed = _decimal_or_none(raw)
        if parsed is None:
            add(
                f"{pipeline}.invalid_{field}",
                SEVERITY_CRITICAL,
                OUTCOME_REJECTED,
                f"{field} is not a valid number: {raw!r}",
            )
        elif integer and parsed != parsed.to_integral_value():
            add(
                f"{pipeline}.invalid_{field}",
                SEVERITY_CRITICAL,
                OUTCOME_REJECTED,
                f"{field} must be an integer (got {raw!r})",
            )
        elif parsed < 0:
            add(
                f"{pipeline}.negative_{field}",
                SEVERITY_CRITICAL,
                OUTCOME_REJECTED,
                f"{field} must not be negative (got {raw!r})",
            )


def _pagination_complete(pagination: Any) -> bool:
    if not isinstance(pagination, dict):
        return False
    if pagination.get("complete") is False:
        return False
    has_more = pagination.get("has_more")
    next_cursor = pagination.get("next_cursor")
    pages = pagination.get("pages")
    if has_more is not False or next_cursor:
        return False
    if pages is not None and (
        not isinstance(pages, int) or isinstance(pages, bool) or pages < 1
    ):
        return False
    return "complete" not in pagination or pagination.get("complete") is True


def _validate_fixture(
    row: dict[str, Any],
    target_table: str,
    add: Callable[..., ValidationIssue],
) -> None:
    fixture_id = row.get("fixture_id")
    if _is_blank(fixture_id):
        add(
            "fixtures.missing_fixture_id",
            SEVERITY_CRITICAL,
            OUTCOME_REJECTED,
            "fixture_id is required",
        )

    home_team_id = row.get("home_team_id")
    away_team_id = row.get("away_team_id")
    if _is_blank(home_team_id) or _is_blank(away_team_id):
        add(
            "fixtures.missing_team_id",
            SEVERITY_CRITICAL,
            OUTCOME_REJECTED,
            "home_team_id and away_team_id are required",
        )
    elif home_team_id == away_team_id:
        add(
            "fixtures.same_team",
            SEVERITY_CRITICAL,
            OUTCOME_REJECTED,
            f"home and away teams must differ (got {home_team_id})",
        )

    status = row.get("status")
    if _is_blank(status):
        add(
            "fixtures.missing_status",
            SEVERITY_CRITICAL,
            OUTCOME_REJECTED,
            "status is required",
        )
    elif status not in KNOWN_FIXTURE_STATUSES:
        add(
            "fixtures.unexpected_status",
            SEVERITY_WARNING,
            OUTCOME_WARNING,
            f"unexpected fixture status {status!r}; row accepted",
        )

    if row.get("kickoff_at") is None:
        add(
            "fixtures.missing_kickoff",
            SEVERITY_CRITICAL,
            OUTCOME_REJECTED,
            "kickoff_at is required",
        )

    if _is_blank(row.get("home_team")) or _is_blank(row.get("away_team")):
        add(
            "fixtures.missing_team_name",
            SEVERITY_WARNING,
            OUTCOME_WARNING,
            "home_team or away_team name is missing",
        )

    _check_nonnegative_fields(
        row, ("home_score", "away_score"), "fixtures", add, integer=True
    )

    home_score = row.get("home_score")
    away_score = row.get("away_score")
    home_missing = home_score is None
    away_missing = away_score is None

    if status == "final" and (home_missing or away_missing):
        add(
            "fixtures.final_missing_score",
            SEVERITY_CRITICAL,
            OUTCOME_REJECTED,
            "final fixtures must include both home_score and away_score",
        )
    elif home_missing != away_missing:
        add(
            "fixtures.incomplete_score_pair",
            SEVERITY_CRITICAL,
            OUTCOME_REJECTED,
            "home_score and away_score must both be present or both be null",
        )
    elif not home_missing and not away_missing and status in {
        "scheduled",
        "postponed",
        "cancelled",
    }:
        add(
            "fixtures.score_on_unfinished_match",
            SEVERITY_WARNING,
            OUTCOME_WARNING,
            f"status {status!r} has scores populated; row accepted",
        )

    # Valid null scores for unfinished matches need no issue; they are accepted.


def _validate_standings_row(
    row: dict[str, Any],
    target_table: str,
    add: Callable[..., ValidationIssue],
) -> None:
    if _is_blank(row.get("team_id")):
        add(
            "standings.missing_team_id",
            SEVERITY_CRITICAL,
            OUTCOME_REJECTED,
            "team_id is required",
        )
    if _is_blank(row.get("competition_season_id")):
        add(
            "standings.missing_competition_season_id",
            SEVERITY_CRITICAL,
            OUTCOME_REJECTED,
            "competition_season_id is required",
        )
    if _is_blank(row.get("season")):
        add(
            "standings.missing_season",
            SEVERITY_CRITICAL,
            OUTCOME_REJECTED,
            "season is required",
        )

    position_raw = row.get("position")
    position = _decimal_or_none(position_raw)
    if position_raw is None or (
        isinstance(position_raw, str) and position_raw.strip() == ""
    ):
        add(
            "standings.missing_position",
            SEVERITY_CRITICAL,
            OUTCOME_REJECTED,
            "position is required",
        )
    elif (
        position is None
        or position != position.to_integral_value()
        or position < 1
        or position > MAX_LEAGUE_POSITION
    ):
        add(
            "standings.invalid_position",
            SEVERITY_CRITICAL,
            OUTCOME_REJECTED,
            (
                "position must be an integer between 1 and "
                f"{MAX_LEAGUE_POSITION} (got {position_raw!r})"
            ),
        )

    _check_nonnegative_fields(
        row,
        STANDINGS_NONNEGATIVE_FIELDS,
        "standings",
        add,
        integer=True,
    )

    numbers = {
        field: _decimal_or_none(row.get(field))
        for field in (
            "played",
            "won",
            "drawn",
            "lost",
            "goals_for",
            "goals_against",
            "goal_difference",
            "points",
        )
    }
    if all(value is not None for value in numbers.values()):
        if numbers["won"] + numbers["drawn"] + numbers["lost"] != numbers["played"]:
            add(
                "standings.played_mismatch",
                SEVERITY_WARNING,
                OUTCOME_WARNING,
                "won + drawn + lost does not equal played; row accepted",
            )
        if numbers["goal_difference"] != numbers["goals_for"] - numbers["goals_against"]:
            add(
                "standings.goal_difference_mismatch",
                SEVERITY_WARNING,
                OUTCOME_WARNING,
                "goal_difference does not equal goals_for - goals_against; row accepted",
            )
        if numbers["points"] != numbers["won"] * 3 + numbers["drawn"]:
            add(
                "standings.points_mismatch",
                SEVERITY_WARNING,
                OUTCOME_WARNING,
                "points does not equal 3 * won + drawn; row accepted",
            )


def _validate_player_row(
    row: dict[str, Any],
    target_table: str,
    add: Callable[..., ValidationIssue],
) -> None:
    if _is_blank(row.get("player_id")):
        add(
            "players.missing_player_id",
            SEVERITY_CRITICAL,
            OUTCOME_REJECTED,
            "player_id is required",
        )
    if _is_blank(row.get("competition_season_id")):
        add(
            "players.missing_competition_season_id",
            SEVERITY_CRITICAL,
            OUTCOME_REJECTED,
            "competition_season_id is required",
        )
    if _is_blank(row.get("season")):
        add(
            "players.missing_season",
            SEVERITY_WARNING,
            OUTCOME_WARNING,
            "season label is missing; row accepted",
        )
    if _is_blank(row.get("team_id")):
        add(
            "players.missing_team_id",
            SEVERITY_CRITICAL,
            OUTCOME_REJECTED,
            "team_id is required",
        )

    _check_nonnegative_fields(
        row, PLAYER_NONNEGATIVE_INT_FIELDS, "players", add, integer=True
    )
    _check_nonnegative_fields(
        row, PLAYER_NONNEGATIVE_DECIMAL_FIELDS, "players", add
    )

    starts = _decimal_or_none(row.get("starts"))
    appearances = _decimal_or_none(row.get("appearances"))
    if (
        starts is not None
        and appearances is not None
        and starts > appearances
    ):
        add(
            "players.starts_exceed_appearances",
            SEVERITY_WARNING,
            OUTCOME_WARNING,
            "starts exceeds appearances; row accepted",
        )


_VALIDATORS = {
    "fixtures": _validate_fixture,
    "standings": _validate_standings_row,
    "players": _validate_player_row,
}


def validate_rows(
    pipeline: str,
    rows: list[dict[str, Any]],
    *,
    pagination: dict[str, Any] | None = None,
) -> ValidationResult:
    """Validate a pipeline's transformed rows.

    Record-level critical issues reject only the affected rows. Warnings keep
    the row. Duplicate stable keys are critical and every copy is rejected.
    If every non-empty input row is rejected, a fatal dataset issue is added so
    the load aborts instead of advancing the watermark with no data. When
    pagination metadata is supplied for a paginated pipeline it must prove the
    extractor reached the final page; otherwise a fatal issue aborts the load.
    """
    if pipeline not in _VALIDATORS:
        raise ValueError(f"Unknown pipeline for validation: {pipeline}")

    target_table = PIPELINE_TARGET_TABLES[pipeline]
    validator = _VALIDATORS[pipeline]
    accepted_rows: list[dict[str, Any]] = []
    rejected_records: list[RejectedRecord] = []
    issues: list[ValidationIssue] = []

    duplicate_counts: dict[str, int] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        key = _key_for_duplicate_check(pipeline, row)
        if key is not None:
            duplicate_counts[key] = duplicate_counts.get(key, 0) + 1

    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            issue = ValidationIssue(
                rule_name="validation.row_not_object",
                severity=SEVERITY_CRITICAL,
                outcome=OUTCOME_REJECTED,
                message=f"Row {index} is not an object",
                target_table=target_table,
                fatal=False,
            )
            issues.append(issue)
            rejected_records.append(
                RejectedRecord(record_key=None, row={}, issues=(issue,))
            )
            continue

        record_key = _record_key(pipeline, row)
        row_issues: list[ValidationIssue] = []
        add = _issue_factory(target_table, record_key, row)

        def add_issue(
            rule_name: str,
            severity: str,
            outcome: str,
            message: str,
            *,
            _add=add,
            _bucket=row_issues,
            **kwargs: Any,
        ) -> ValidationIssue:
            issue = _add(rule_name, severity, outcome, message, **kwargs)
            _bucket.append(issue)
            return issue

        duplicate_key = _key_for_duplicate_check(pipeline, row)
        if duplicate_key is not None and duplicate_counts.get(duplicate_key, 0) > 1:
            label = {
                "fixtures": "fixture ID",
                "players": "player-season record",
                "standings": "team-season record",
            }.get(pipeline, "stable key")
            add_issue(
                f"{pipeline}.duplicate_key",
                SEVERITY_CRITICAL,
                OUTCOME_REJECTED,
                f"duplicate {label} in snapshot: {duplicate_key}",
            )

        validator(row, target_table, add_issue)
        issues.extend(row_issues)

        if any(issue.severity == SEVERITY_CRITICAL for issue in row_issues):
            rejected_records.append(
                RejectedRecord(
                    record_key=record_key,
                    row=row,
                    issues=tuple(row_issues),
                )
            )
        else:
            accepted_rows.append(row)

    if rows and not accepted_rows and rejected_records:
        fatal_issue = ValidationIssue(
            rule_name="validation.all_rows_rejected",
            severity=SEVERITY_CRITICAL,
            outcome=OUTCOME_FAILED,
            message=(
                f"All {len(rows)} row(s) failed critical validation; "
                "no data was loaded"
            ),
            target_table=target_table,
            fatal=True,
        )
        issues.append(fatal_issue)

    if pipeline in PAGINATED_PIPELINES and pagination is not None:
        if not _pagination_complete(pagination):
            has_more = pagination.get("has_more") if isinstance(pagination, dict) else None
            next_cursor = (
                pagination.get("next_cursor") if isinstance(pagination, dict) else None
            )
            issues.append(
                ValidationIssue(
                    rule_name=f"{pipeline}.incomplete_pagination",
                    severity=SEVERITY_CRITICAL,
                    outcome=OUTCOME_FAILED,
                    message=(
                        "Extraction pagination is incomplete "
                        f"(has_more={has_more!r}, "
                        f"next_cursor={next_cursor!r}); "
                        "refusing to load data"
                    ),
                    target_table=target_table,
                    fatal=True,
                )
            )

    return ValidationResult(
        accepted_rows=accepted_rows,
        rejected_records=rejected_records,
        issues=issues,
    )

"""Table schemas, value normalization and CSV serialization.

The incremental loader compares normalized values so repeated runs with the
same source data are treated as no-ops instead of rewriting every row.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP


class NormalizationError(ValueError):
    """Raised when a value cannot be converted to a table column type."""


def parse_utc_datetime(value: object) -> datetime | None:
    """Return a naive UTC datetime for API timestamps or database values."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        if value.tzinfo is not None:
            return value.astimezone(timezone.utc).replace(tzinfo=None, microsecond=0)
        return value.replace(microsecond=0)

    text = str(value).strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError as exc:
        raise NormalizationError(f"Invalid datetime value: {value!r}") from exc
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    # MySQL DATETIME columns in this project store whole seconds.
    return parsed.replace(microsecond=0)


def normalize_value(value: object, kind: str) -> object:
    if value is None:
        return None
    if isinstance(value, float) and value != value:  # NaN from pandas-style sources
        return None

    if kind == "str":
        text = str(value).strip()
        return text if text != "" else None
    if kind == "int":
        if isinstance(value, bool):
            return int(value)
        if isinstance(value, str) and value.strip() == "":
            return None
        return int(value)
    if kind == "datetime":
        return parse_utc_datetime(value)
    if kind == "decimal2":
        if isinstance(value, str) and value.strip() == "":
            return None
        try:
            number = value if isinstance(value, Decimal) else Decimal(str(value))
        except Exception as exc:
            raise NormalizationError(f"Invalid decimal value: {value!r}") from exc
        if not number.is_finite():
            return None
        return number.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    raise NormalizationError(f"Unknown column kind: {kind}")


@dataclass(frozen=True)
class ColumnSpec:
    name: str
    kind: str


@dataclass(frozen=True)
class TableSpec:
    name: str
    key_columns: tuple[str, ...]
    columns: tuple[ColumnSpec, ...]
    touch_updated_at: bool = False

    @property
    def column_names(self) -> tuple[str, ...]:
        return tuple(column.name for column in self.columns)

    def normalize_row(self, row: dict[str, object], *, require_keys: bool = True) -> dict[str, object]:
        normalized: dict[str, object] = {}
        for column in self.columns:
            raw = row.get(column.name)
            normalized[column.name] = normalize_value(raw, column.kind)
        if require_keys:
            missing = [key for key in self.key_columns if normalized.get(key) in (None, "")]
            if missing:
                raise NormalizationError(
                    f"Missing stable key column(s) for {self.name}: {', '.join(missing)}"
                )
        return normalized

    def key_for(self, row: dict[str, object]) -> tuple[object, ...]:
        return tuple(row.get(column) for column in self.key_columns)

    def serialize_row(self, row: dict[str, object]) -> dict[str, str]:
        serialized: dict[str, str] = {}
        for column in self.columns:
            value = row.get(column.name)
            if value is None:
                serialized[column.name] = ""
            elif column.kind == "datetime":
                serialized[column.name] = parse_utc_datetime(value).strftime("%Y-%m-%d %H:%M:%S")
            elif column.kind == "decimal2":
                serialized[column.name] = format(normalize_value(value, "decimal2"), "f")
            else:
                serialized[column.name] = str(value)
        return serialized

    def deserialize_row(self, raw: dict[str, str]) -> dict[str, object]:
        row: dict[str, object] = {}
        for column in self.columns:
            value = raw.get(column.name, "")
            row[column.name] = normalize_value(value if value != "" else None, column.kind)
        return row


def _c(name: str, kind: str) -> ColumnSpec:
    return ColumnSpec(name=name, kind=kind)


STANDINGS = TableSpec(
    name="standings",
    key_columns=("team_id", "competition_season_id"),
    columns=(
        _c("team_id", "str"),
        _c("competition_season_id", "str"),
        _c("season", "str"),
        _c("position", "int"),
        _c("team_name", "str"),
        _c("short_name", "str"),
        _c("played", "int"),
        _c("won", "int"),
        _c("drawn", "int"),
        _c("lost", "int"),
        _c("goals_for", "int"),
        _c("goals_against", "int"),
        _c("goal_difference", "int"),
        _c("points", "int"),
        _c("form", "str"),
    ),
    touch_updated_at=True,
)

FIXTURES = TableSpec(
    name="fixtures",
    key_columns=("fixture_id",),
    columns=(
        _c("fixture_id", "str"),
        _c("season", "str"),
        _c("home_team_id", "str"),
        _c("home_team", "str"),
        _c("away_team_id", "str"),
        _c("away_team", "str"),
        _c("kickoff_at", "datetime"),
        _c("status", "str"),
        _c("home_score", "int"),
        _c("away_score", "int"),
    ),
)

PLAYERS = TableSpec(
    name="players",
    key_columns=("player_id",),
    columns=(
        _c("player_id", "str"),
        _c("known_as", "str"),
        _c("first_name", "str"),
        _c("last_name", "str"),
        _c("team_id", "str"),
        _c("team_name", "str"),
        _c("team_short_name", "str"),
    ),
)

PLAYER_STATS = TableSpec(
    name="player_stats",
    key_columns=("player_id", "competition_season_id"),
    columns=(
        _c("player_id", "str"),
        _c("competition_season_id", "str"),
        _c("team_id", "str"),
        _c("team_name", "str"),
        _c("team_short_name", "str"),
        _c("season", "str"),
        _c("appearances", "int"),
        _c("starts", "int"),
        _c("minutes", "int"),
        _c("goals", "int"),
        _c("assists", "int"),
        _c("own_goals", "int"),
        _c("penalties_saved", "int"),
        _c("penalties_missed", "int"),
        _c("yellow_cards", "int"),
        _c("red_cards", "int"),
        _c("saves", "int"),
        _c("goals_conceded_on_pitch", "int"),
        _c("tackles", "int"),
        _c("recoveries", "int"),
        _c("clearances_blocks_interceptions", "int"),
        _c("goals_per_90", "decimal2"),
        _c("assists_per_90", "decimal2"),
        _c("saves_per_90", "decimal2"),
        _c("tackles_per_90", "decimal2"),
        _c("recoveries_per_90", "decimal2"),
        _c("clearances_blocks_interceptions_per_90", "decimal2"),
        _c("xg", "decimal2"),
        _c("xa", "decimal2"),
        _c("xgc", "decimal2"),
        _c("xg_per_90", "decimal2"),
        _c("xa_per_90", "decimal2"),
    ),
)

# The players pipeline writes a single Silver artifact containing player
# identity fields plus season statistics, matching the historical CSV layout.
PLAYER_BUNDLE = TableSpec(
    name="player_stats_clean",
    key_columns=("player_id", "competition_season_id"),
    columns=PLAYERS.columns
    + tuple(
        c
        for c in PLAYER_STATS.columns
        if c.name not in ("player_id", "team_id", "team_name", "team_short_name")
    ),
)

PIPELINE_SPECS: dict[str, TableSpec] = {
    "standings": STANDINGS,
    "fixtures": FIXTURES,
    "players": PLAYER_BUNDLE,
}

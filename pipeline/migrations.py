"""Ordered, checksum-verified SQL migration runner."""

from __future__ import annotations

import hashlib
from pathlib import Path

import mysql.connector

from pipeline.config import REPO_ROOT, Settings

DEFAULT_MIGRATIONS_DIR = REPO_ROOT / "db" / "migrations"


class MigrationError(RuntimeError):
    """Raised when a migration cannot be applied safely."""


def split_sql_statements(sql: str) -> list[str]:
    """Split SQL on semicolons outside quotes and comments."""
    statements: list[str] = []
    current: list[str] = []
    in_single = False
    in_double = False
    in_backtick = False
    in_line_comment = False
    in_block_comment = False
    i = 0
    length = len(sql)

    while i < length:
        char = sql[i]
        nxt = sql[i + 1] if i + 1 < length else ""
        prev = sql[i - 1] if i > 0 else ""

        if in_line_comment:
            if char in "\r\n":
                in_line_comment = False
                current.append(char)
            i += 1
            continue

        if in_block_comment:
            if char == "*" and nxt == "/":
                in_block_comment = False
                i += 2
            else:
                i += 1
            continue

        if in_single:
            current.append(char)
            if char == "'":
                if nxt == "'":  # escaped quote
                    current.append(nxt)
                    i += 2
                    continue
                if prev != "\\":
                    in_single = False
            i += 1
            continue

        if in_double:
            current.append(char)
            if char == '"' and prev != "\\":
                in_double = False
            i += 1
            continue

        if in_backtick:
            current.append(char)
            if char == "`":
                in_backtick = False
            i += 1
            continue

        if char == "-" and nxt == "-" and (i + 2 >= length or sql[i + 2].isspace()):
            in_line_comment = True
            i += 2
            continue
        if char == "#":
            in_line_comment = True
            i += 1
            continue
        if char == "/" and nxt == "*":
            in_block_comment = True
            i += 2
            continue
        if char == "'":
            in_single = True
            current.append(char)
            i += 1
            continue
        if char == '"':
            in_double = True
            current.append(char)
            i += 1
            continue
        if char == "`":
            in_backtick = True
            current.append(char)
            i += 1
            continue
        if char == ";":
            statement = "".join(current).strip()
            if statement:
                statements.append(statement)
            current = []
            i += 1
            continue

        current.append(char)
        i += 1

    trailing = "".join(current).strip()
    if trailing:
        statements.append(trailing)
    return statements


def _file_checksum(path: Path) -> str:
    # Normalize line endings so a migration keeps the same checksum on
    # Windows and Linux checkouts.
    normalized = (
        path.read_text(encoding="utf-8")
        .replace("\r\n", "\n")
        .replace("\r", "\n")
    )
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _ensure_migrations_table(connection: mysql.connector.MySQLConnection) -> None:
    cursor = connection.cursor()
    try:
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version    VARCHAR(255) NOT NULL,
                name       VARCHAR(255) NOT NULL,
                checksum   CHAR(64) NOT NULL,
                applied_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (version)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
            """
        )
    finally:
        cursor.close()


def _table_exists(cursor, database: str, table: str) -> bool:
    cursor.execute(
        """
        SELECT 1 AS found
        FROM information_schema.TABLES
        WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s
        """,
        (database, table),
    )
    return cursor.fetchone() is not None


def _table_columns(cursor, database: str, table: str) -> set[str]:
    cursor.execute(
        """
        SELECT COLUMN_NAME
        FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s
        """,
        (database, table),
    )
    return {row["COLUMN_NAME"] for row in cursor.fetchall()}


def _primary_key_columns(cursor, database: str, table: str) -> list[str]:
    cursor.execute(
        """
        SELECT COLUMN_NAME
        FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = %s
          AND TABLE_NAME = %s
          AND INDEX_NAME = 'PRIMARY'
        ORDER BY SEQ_IN_INDEX
        """,
        (database, table),
    )
    return [row["COLUMN_NAME"] for row in cursor.fetchall()]


def _index_exists(cursor, database: str, table: str, index_name: str) -> bool:
    cursor.execute(
        """
        SELECT 1 AS found
        FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = %s
          AND TABLE_NAME = %s
          AND INDEX_NAME = %s
        LIMIT 1
        """,
        (database, table, index_name),
    )
    return cursor.fetchone() is not None


def _view_definition(cursor, database: str, view: str) -> str:
    cursor.execute(
        """
        SELECT VIEW_DEFINITION
        FROM information_schema.VIEWS
        WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s
        """,
        (database, view),
    )
    row = cursor.fetchone()
    return str(row["VIEW_DEFINITION"] or "") if row else ""


def _migration_already_in_baseline(
    cursor, database: str, version: str
) -> bool:
    """Detect a fresh baseline created from the latest db/init.sql.

    Existing databases created from an older baseline still execute every
    pending migration normally. Fresh databases already contain the structural
    effects of migrations folded into init.sql, so those migrations are
    recorded without replaying non-idempotent ALTER statements.
    """
    if version == "001_phase2_incremental":
        if not all(
            _table_exists(cursor, database, table)
            for table in ("standings", "fixtures", "etl_watermarks")
        ):
            return False
        if not {
            "competition_season_id",
            "season",
        }.issubset(_table_columns(cursor, database, "standings")):
            return False
        if _primary_key_columns(cursor, database, "standings") != [
            "team_id",
            "competition_season_id",
        ]:
            return False
        if not _index_exists(
            cursor, database, "fixtures", "idx_fixtures_season_kickoff"
        ):
            return False
        return "season" in _table_columns(cursor, database, "gold_standings")

    if version == "003_player_season_team":
        if not {"team_name", "team_short_name"}.issubset(
            _table_columns(cursor, database, "player_stats")
        ):
            return False
        definition = (
            _view_definition(cursor, database, "gold_player_stats")
            .lower()
            .replace("`", "")
        )
        return "ps.team_name" in definition and "ps.team_short_name" in definition

    return False


def apply_migrations(
    settings: Settings,
    *,
    database: str | None = None,
    migrations_dir: Path | None = None,
) -> list[str]:
    """Apply pending *.sql migrations in filename order.

    Returns the list of versions applied during this invocation. Already
    applied migrations are verified by checksum and skipped.
    """
    directory = migrations_dir or DEFAULT_MIGRATIONS_DIR
    files = sorted(directory.glob("*.sql"))
    if not files:
        return []

    database_name = database or settings.db_name
    connection = mysql.connector.connect(**settings.db_config(database), autocommit=True)
    applied_now: list[str] = []
    cursor = None
    try:
        _ensure_migrations_table(connection)
        cursor = connection.cursor(dictionary=True)

        for path in files:
            version = path.stem
            checksum = _file_checksum(path)
            cursor.execute(
                "SELECT checksum FROM schema_migrations WHERE version = %s",
                (version,),
            )
            existing = cursor.fetchone()
            if existing:
                if existing["checksum"] != checksum:
                    raise MigrationError(
                        f"Migration {version} was already applied with a different "
                        "checksum; create a new migration instead of editing it."
                    )
                continue

            if _migration_already_in_baseline(cursor, database_name, version):
                cursor.execute(
                    """
                    INSERT INTO schema_migrations (version, name, checksum)
                    VALUES (%s, %s, %s)
                    """,
                    (version, path.name, checksum),
                )
                applied_now.append(version)
                continue

            statements = split_sql_statements(path.read_text(encoding="utf-8"))
            for index, statement in enumerate(statements, start=1):
                try:
                    cursor.execute(statement)
                    if cursor.with_rows:
                        cursor.fetchall()
                except mysql.connector.Error as exc:
                    raise MigrationError(
                        f"Migration {version} failed at statement {index}: {exc}"
                    ) from exc

            cursor.execute(
                "INSERT INTO schema_migrations (version, name, checksum) VALUES (%s, %s, %s)",
                (version, path.name, checksum),
            )
            applied_now.append(version)

        return applied_now
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def baseline_statements(init_sql_path: Path) -> list[str]:
    """Return init.sql statements without its CREATE DATABASE / USE lines."""
    statements = split_sql_statements(init_sql_path.read_text(encoding="utf-8"))
    return [
        statement
        for statement in statements
        if not statement.upper().startswith(("CREATE DATABASE", "USE "))
    ]


def apply_baseline_schema(
    connection: mysql.connector.MySQLConnection, init_sql_path: Path
) -> None:
    cursor = connection.cursor()
    try:
        for statement in baseline_statements(init_sql_path):
            cursor.execute(statement)
            if cursor.with_rows:
                cursor.fetchall()
        connection.commit()
    finally:
        cursor.close()


def initialize_database(
    settings: Settings,
    *,
    database: str | None = None,
    migrations_dir: Path | None = None,
    init_sql_path: Path | None = None,
) -> dict[str, object]:
    """Create the baseline schema on a fresh database, then apply migrations.

    Existing databases are only migrated, so pre-migration views are never
    recreated underneath already-applied schema changes.
    """
    connection = mysql.connector.connect(
        **settings.db_config(database), autocommit=True
    )
    baseline_created = False
    cursor = None
    try:
        cursor = connection.cursor()
        cursor.execute("SHOW TABLES LIKE 'standings'")
        baseline_created = cursor.fetchone() is None
    finally:
        if cursor is not None:
            cursor.close()
        if baseline_created:
            apply_baseline_schema(
                connection, init_sql_path or REPO_ROOT / "db" / "init.sql"
            )
        connection.close()

    applied = apply_migrations(
        settings, database=database, migrations_dir=migrations_dir
    )
    return {"baseline_created": baseline_created, "applied_migrations": applied}

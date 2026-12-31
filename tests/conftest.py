"""Shared pytest fixtures.

Every database test creates a uniquely named isolated MySQL database, applies
the baseline schema and migrations, and drops that database afterwards. The
configured production/local database in .env is never used by tests.
"""

from __future__ import annotations

import sys
import uuid
from pathlib import Path

import mysql.connector
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.config import Settings
from pipeline.migrations import apply_baseline_schema, apply_migrations

TEST_DB_PREFIX = "premier_league_analytics_test_"


def _server_connection(settings: Settings, *, with_database: str | None = None):
    return mysql.connector.connect(
        host=settings.db_host,
        port=settings.db_port,
        user=settings.db_user,
        password=settings.db_password,
        database=with_database,
        autocommit=True,
    )


def _create_test_database(init_sql_path: Path | None = None) -> Settings:
    base = Settings.from_env()
    name = f"{TEST_DB_PREFIX}{uuid.uuid4().hex[:8]}"
    connection = _server_connection(base)
    try:
        cursor = connection.cursor()
        try:
            cursor.execute(
                f"CREATE DATABASE `{name}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci"
            )
        finally:
            cursor.close()
    finally:
        connection.close()

    settings = base.with_overrides(db_name=name)
    schema_connection = _server_connection(settings, with_database=name)
    try:
        apply_baseline_schema(
            schema_connection,
            init_sql_path or REPO_ROOT / "db" / "init.sql",
        )
    finally:
        schema_connection.close()
    return settings


def _drop_test_database(settings: Settings) -> None:
    if not settings.db_name.startswith(TEST_DB_PREFIX):
        raise RuntimeError(
            f"Refusing to drop non-test database: {settings.db_name}"
        )
    connection = _server_connection(settings)
    try:
        cursor = connection.cursor()
        try:
            cursor.execute(f"DROP DATABASE IF EXISTS `{settings.db_name}`")
        finally:
            cursor.close()
    finally:
        connection.close()


@pytest.fixture
def unmigrated_settings(tmp_path):
    """Latest baseline schema from db/init.sql with migrations not yet recorded."""
    settings = _create_test_database().with_overrides(data_dir=tmp_path / "data")
    try:
        yield settings
    finally:
        _drop_test_database(settings)


@pytest.fixture
def legacy_settings(tmp_path):
    """Pre-migration schema used to verify upgrades of older databases."""
    settings = _create_test_database(
        REPO_ROOT / "tests" / "legacy_schema.sql"
    ).with_overrides(data_dir=tmp_path / "data")
    try:
        yield settings
    finally:
        _drop_test_database(settings)


@pytest.fixture
def test_settings(unmigrated_settings):
    apply_migrations(unmigrated_settings)
    return unmigrated_settings

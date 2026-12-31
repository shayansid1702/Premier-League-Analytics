"""MySQL connection and transaction helpers."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

import mysql.connector

from pipeline.config import Settings


@contextmanager
def db_transaction(
    settings: Settings, *, database: str | None = None
) -> Iterator[tuple[mysql.connector.MySQLConnection, mysql.connector.cursor.MySQLCursor]]:
    """Open a transaction, commit on success and roll back on any error."""
    connection = mysql.connector.connect(**settings.db_config(database))
    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        yield connection, cursor
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def fetch_all_dicts(
    settings: Settings, query: str, params: tuple[object, ...] = ()
) -> list[dict[str, object]]:
    connection = mysql.connector.connect(**settings.db_config())
    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(query, params)
        return list(cursor.fetchall())
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()

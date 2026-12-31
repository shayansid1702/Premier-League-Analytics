"""Environment-backed configuration shared by every pipeline stage."""

from __future__ import annotations

import os
from dataclasses import dataclass, replace
from pathlib import Path
from urllib.parse import unquote, urlparse

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(REPO_ROOT / ".env")

DEFAULT_SEASON_ID = "csn_5scye4v3h0a9ea5f629c0sbr0k"
DEFAULT_API_BASE_URL = "https://api.premierlytics.com/v1"


def _database_env() -> dict[str, object]:
    """Resolve MySQL settings from local env vars or a Railway-style URL.

    Supports:
    - DB_HOST / DB_PORT / DB_USER / DB_PASSWORD / DB_NAME (local + Docker)
    - MYSQL_URL or DATABASE_URL (Railway MySQL connection string)
    - MYSQLHOST / MYSQLPORT / MYSQLUSER / MYSQLPASSWORD / MYSQLDATABASE
    """
    url = (
        os.getenv("MYSQL_URL")
        or os.getenv("DATABASE_URL")
        or os.getenv("DB_URL")
        or ""
    ).strip()
    parsed = urlparse(url) if url else None

    def from_url(attr: str):
        if parsed is None:
            return None
        if attr == "port":
            try:
                return parsed.port
            except ValueError:
                return None
        return getattr(parsed, attr)

    url_host = from_url("hostname")
    url_port = from_url("port")
    url_user = from_url("username")
    url_password = from_url("password")
    url_name = parsed.path.lstrip("/") if parsed and parsed.path else None

    return {
        "db_host": os.getenv("DB_HOST") or os.getenv("MYSQLHOST") or url_host or "localhost",
        "db_port": int(
            os.getenv("DB_PORT")
            or os.getenv("MYSQLPORT")
            or url_port
            or 3306
        ),
        "db_user": (
            os.getenv("DB_USER")
            or os.getenv("MYSQLUSER")
            or (unquote(url_user) if url_user else None)
            or "root"
        ),
        "db_password": (
            os.getenv("DB_PASSWORD")
            or os.getenv("MYSQLPASSWORD")
            or (unquote(url_password) if url_password else None)
            or ""
        ),
        "db_name": (
            os.getenv("DB_NAME")
            or os.getenv("MYSQLDATABASE")
            or url_name
            or "premier_league_analytics"
        ),
    }


@dataclass(frozen=True)
class Settings:
    db_host: str
    db_port: int
    db_user: str
    db_password: str
    db_name: str
    season_id: str
    api_key: str
    api_base_url: str
    data_dir: Path
    request_timeout: float = 30.0
    max_retries: int = 3
    fixtures_page_limit: int = 100
    player_stats_page_limit: int = 200

    @classmethod
    def from_env(cls, **overrides: object) -> "Settings":
        values: dict[str, object] = {
            **_database_env(),
            "season_id": os.getenv("SEASON_ID") or DEFAULT_SEASON_ID,
            "api_key": os.getenv("PREMIERLYTICS_API_KEY", ""),
            "api_base_url": os.getenv("PREMIERLYTICS_API_BASE_URL", DEFAULT_API_BASE_URL).rstrip("/"),
            "data_dir": Path(os.getenv("PIPELINE_DATA_DIR", str(REPO_ROOT / "data"))),
            "request_timeout": float(os.getenv("PIPELINE_REQUEST_TIMEOUT", "30")),
            "max_retries": int(os.getenv("PIPELINE_MAX_RETRIES", "3")),
        }

        allowed = {field.name for field in cls.__dataclass_fields__.values()}
        unknown = set(overrides) - allowed
        if unknown:
            raise TypeError(f"Unknown Settings override(s): {', '.join(sorted(unknown))}")
        values.update(overrides)
        return cls(**values)

    def with_overrides(self, **overrides: object) -> "Settings":
        return replace(self, **overrides)

    def db_config(self, database: str | None = None) -> dict[str, object]:
        return {
            "host": self.db_host,
            "port": self.db_port,
            "user": self.db_user,
            "password": self.db_password,
            "database": database or self.db_name,
        }

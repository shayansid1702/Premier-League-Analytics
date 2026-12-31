import asyncio
import logging
import os
import threading
import time
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime, timezone
from pathlib import Path

import mysql.connector
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.database import get_db_connection

logger = logging.getLogger("uvicorn.error")
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

DEFAULT_CORS_ORIGINS = [
    "http://127.0.0.1:5500",
    "http://localhost:5500",
    "http://127.0.0.1:8080",
    "http://localhost:8080",
]


def _cors_origins() -> list[str]:
    raw = os.getenv("CORS_ORIGINS", "").strip()
    if not raw:
        return DEFAULT_CORS_ORIGINS
    origins = [origin.strip().rstrip("/") for origin in raw.split(",") if origin.strip()]
    return origins or DEFAULT_CORS_ORIGINS


CORS_ORIGINS = _cors_origins()
ETL_LOCK_NAME = "premier_league_etl"


def _running_on_railway() -> bool:
    return bool(
        os.getenv("RAILWAY_ENVIRONMENT_NAME") or os.getenv("RAILWAY_SERVICE_NAME")
    )


def _env_flag(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is not None and raw.strip():
        return raw.strip().lower() in {"1", "true", "yes", "on"}
    return default


def _auto_bootstrap_enabled() -> bool:
    # On Railway a fresh database should be populated on first boot. Local
    # development remains explicit so an empty dev DB is never fetched by surprise.
    return _env_flag("AUTO_BOOTSTRAP", _running_on_railway())


def _scheduler_enabled() -> bool:
    return _env_flag("ENABLE_SCHEDULER", _running_on_railway())


def _run_all_pipelines(settings, label: str) -> None:
    from pipeline.runner import run_pipeline
    from pipeline.tables import PIPELINE_SPECS

    for pipeline in PIPELINE_SPECS:
        manifest = run_pipeline(pipeline, settings)
        logger.info(
            "%s %s load complete: %s records",
            label,
            pipeline,
            manifest.get("transformed_count"),
        )


def _initialize_database_with_retry() -> None:
    from pipeline.config import Settings
    from pipeline.migrations import initialize_database

    attempts = max(1, int(os.getenv("DB_INIT_MAX_ATTEMPTS", "10")))
    delay = max(0.0, float(os.getenv("DB_INIT_RETRY_SECONDS", "3")))
    for attempt in range(1, attempts + 1):
        try:
            result = initialize_database(Settings.from_env())
            logger.info(
                "Database ready: baseline_created=%s applied_migrations=%s",
                result["baseline_created"],
                result["applied_migrations"],
            )
            return
        except Exception as exc:
            if attempt >= attempts:
                raise RuntimeError(
                    f"Database initialization failed after {attempts} attempts: {exc}"
                ) from exc
            logger.warning(
                "Database initialization attempt %s/%s failed: %s",
                attempt,
                attempts,
                exc,
            )
            time.sleep(delay)


def _bootstrap_if_empty() -> None:
    """Run the first ETL load when the database has no standings yet."""
    from pipeline.config import Settings

    settings = Settings.from_env()
    connection = None
    cursor = None
    lock_acquired = False
    try:
        connection = mysql.connector.connect(**settings.db_config(), autocommit=True)
        cursor = connection.cursor()
        cursor.execute("SELECT GET_LOCK(%s, 0)", (ETL_LOCK_NAME,))
        row = cursor.fetchone()
        if not row or row[0] != 1:
            return
        lock_acquired = True
        cursor.execute("SELECT COUNT(*) FROM standings")
        if int(cursor.fetchone()[0]) > 0:
            return

        logger.info("No standings data found; running initial ETL load")
        _run_all_pipelines(settings, "Initial")
    except Exception:
        logger.exception("Initial ETL bootstrap failed")
    finally:
        if connection is not None:
            if lock_acquired:
                try:
                    cursor.execute("SELECT RELEASE_LOCK(%s)", (ETL_LOCK_NAME,))
                    cursor.fetchone()
                except Exception:
                    pass
            if cursor is not None:
                try:
                    cursor.close()
                except Exception:
                    pass
            connection.close()


def _scheduled_run_already_started(cursor, scheduled_for: datetime) -> bool:
    cursor.execute(
        """
        SELECT 1
        FROM etl_run_logs
        WHERE pipeline_name = 'standings' AND started_at >= %s
        LIMIT 1
        """,
        (scheduled_for,),
    )
    return cursor.fetchone() is not None


def _maybe_run_scheduled_etl(scheduled_for: datetime) -> None:
    from pipeline.config import Settings

    settings = Settings.from_env()
    connection = None
    cursor = None
    lock_acquired = False
    try:
        connection = mysql.connector.connect(**settings.db_config(), autocommit=True)
        cursor = connection.cursor()
        cursor.execute("SELECT GET_LOCK(%s, 0)", (ETL_LOCK_NAME,))
        row = cursor.fetchone()
        if not row or row[0] != 1:
            return
        lock_acquired = True
        if _scheduled_run_already_started(cursor, scheduled_for):
            return
        logger.info("Starting scheduled daily ETL load")
        _run_all_pipelines(settings, "Scheduled")
        logger.info("Scheduled daily ETL load complete")
    finally:
        if connection is not None:
            if lock_acquired:
                try:
                    cursor.execute("SELECT RELEASE_LOCK(%s)", (ETL_LOCK_NAME,))
                    cursor.fetchone()
                except Exception:
                    pass
            if cursor is not None:
                try:
                    cursor.close()
                except Exception:
                    pass
            connection.close()


def _scheduler_loop(stop_event: threading.Event) -> None:
    try:
        hour = int(os.getenv("ETL_SCHEDULE_HOUR_UTC", "6"))
        minute = int(os.getenv("ETL_SCHEDULE_MINUTE_UTC", "0"))
    except ValueError:
        hour, minute = 6, 0
    hour = min(max(hour, 0), 23)
    minute = min(max(minute, 0), 59)
    logger.info("Daily ETL scheduler enabled for %02d:%02d UTC", hour, minute)

    while not stop_event.is_set():
        try:
            now = datetime.now(timezone.utc)
            scheduled_today = now.replace(
                hour=hour, minute=minute, second=0, microsecond=0
            )
            if now >= scheduled_today:
                _maybe_run_scheduled_etl(scheduled_today.replace(tzinfo=None))
        except Exception:
            logger.exception("Scheduled ETL run failed")
        if stop_event.wait(30.0):
            break


@asynccontextmanager
async def lifespan(app: FastAPI):
    if os.getenv("SKIP_DB_INIT", "").strip().lower() not in {"1", "true", "yes"}:
        await asyncio.to_thread(_initialize_database_with_retry)
    if _auto_bootstrap_enabled():
        threading.Thread(
            target=_bootstrap_if_empty,
            name="etl-bootstrap",
            daemon=True,
        ).start()
    stop_scheduler = threading.Event()
    if _scheduler_enabled():
        threading.Thread(
            target=_scheduler_loop,
            args=(stop_scheduler,),
            name="etl-scheduler",
            daemon=True,
        ).start()
    try:
        yield
    finally:
        stop_scheduler.set()


app = FastAPI(
    title="Premier League Analytics API",
    description="Backend API for Premier League Analytics",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials="*" not in CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


@contextmanager
def db_cursor():
    """Yield a dictionary cursor and always close the connection."""
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        yield cursor
    finally:
        cursor.close()
        connection.close()


# Fields that may be used to sort the player leaderboard.
PLAYER_SORT_FIELDS = {
    "goals",
    "assists",
    "goal_contributions",
    "minutes",
    "appearances",
    "starts",
    "xg",
    "xa",
    "goals_per_90",
    "assists_per_90",
    "yellow_cards",
    "red_cards",
    "saves",
    "tackles",
    "recoveries",
    "clearances_blocks_interceptions",
}


@app.get("/")
def home():
    index = FRONTEND_DIR / "index.html"
    if index.is_file():
        return FileResponse(index)
    return {
        "message": "Welcome to Premier League Analytics API",
        "status": "Running"
    }


@app.get("/health")
def health():
    try:
        with db_cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        return {"status": "ok"}
    except Exception as e:
        return JSONResponse(
            status_code=503,
            content={"status": "error", "detail": str(e)},
        )


def _standings_has_season(cursor) -> bool:
    """Support databases that have not yet applied migration 001."""
    cursor.execute("SHOW COLUMNS FROM gold_standings LIKE 'season'")
    return cursor.fetchone() is not None


@app.get("/api/seasons")
def get_seasons():
    """Return every season label available in standings or fixtures, newest first."""
    try:
        with db_cursor() as cursor:
            queries = [
                "SELECT season FROM fixtures WHERE season IS NOT NULL AND season <> ''"
            ]
            if _standings_has_season(cursor):
                queries.insert(
                    0,
                    "SELECT season FROM standings WHERE season IS NOT NULL AND season <> ''",
                )
            cursor.execute(
                " UNION ".join(queries) + " ORDER BY season DESC"
            )
            seasons = [row["season"] for row in cursor.fetchall()]

        return {
            "count": len(seasons),
            "seasons": seasons,
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Database error: {str(e)}"
        )


@app.get("/api/standings")
def get_standings(
    season: str | None = Query(None, description="Season label, e.g. 2026-27. Defaults to the latest loaded season.")
):
    season = season.strip() if season else None

    try:
        with db_cursor() as cursor:
            if not _standings_has_season(cursor):
                cursor.execute("""
                    SELECT *
                    FROM gold_standings
                    ORDER BY position
                """)
            elif season:
                cursor.execute("""
                    SELECT *
                    FROM gold_standings
                    WHERE season = %s
                    ORDER BY position
                """, (season,))
            else:
                cursor.execute("""
                    SELECT *
                    FROM gold_standings
                    WHERE season = (SELECT MAX(season) FROM gold_standings)
                    ORDER BY position
                """)

            standings = cursor.fetchall()

        return {
            "count": len(standings),
            "standings": standings
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Database error: {str(e)}"
        )


@app.get("/api/teams")
def get_teams(
    season: str | None = Query(None, description="Season label. Defaults to the latest loaded season.")
):
    season = season.strip() if season else None

    try:
        with db_cursor() as cursor:
            if not _standings_has_season(cursor):
                cursor.execute("""
                    SELECT team_id, team_name, short_name, position,
                           CAST(NULL AS CHAR) AS season
                    FROM gold_standings
                    ORDER BY position
                """)
            elif season:
                cursor.execute("""
                    SELECT team_id, team_name, short_name, position, season
                    FROM gold_standings
                    WHERE season = %s
                    ORDER BY position
                """, (season,))
            else:
                cursor.execute("""
                    SELECT team_id, team_name, short_name, position, season
                    FROM gold_standings
                    WHERE season = (SELECT MAX(season) FROM gold_standings)
                    ORDER BY position
                """)

            teams = cursor.fetchall()

        return {
            "count": len(teams),
            "teams": teams
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Database error: {str(e)}"
        )


@app.get("/api/teams/{team_id}")
def get_team_details(
    team_id: str,
    season: str | None = Query(None, description="Season label. Defaults to the latest loaded season.")
):
    season = season.strip() if season else None

    try:
        with db_cursor() as cursor:
            if not _standings_has_season(cursor):
                cursor.execute("""
                    SELECT *
                    FROM gold_standings
                    WHERE team_id = %s
                """, (team_id,))
            elif season:
                cursor.execute("""
                    SELECT *
                    FROM gold_standings
                    WHERE team_id = %s AND season = %s
                """, (team_id, season))
            else:
                cursor.execute("""
                    SELECT *
                    FROM gold_standings
                    WHERE team_id = %s
                      AND season = (SELECT MAX(season) FROM gold_standings)
                """, (team_id,))

            team = cursor.fetchone()

        if not team:
            raise HTTPException(
                status_code=404,
                detail="Team not found"
            )

        return team

    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Database error: {str(e)}"
        )


@app.get("/api/teams/{team_id}/players")
def get_team_players(team_id: str):

    try:
        with db_cursor() as cursor:
            cursor.execute("""
                SELECT *
                FROM gold_player_stats
                WHERE team_id = %s
                ORDER BY goals DESC, assists DESC, minutes DESC
            """, (team_id,))

            players = cursor.fetchall()

        return {
            "count": len(players),
            "players": players
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Database error: {str(e)}"
        )


@app.get("/api/fixtures")
def get_fixtures():

    try:
        with db_cursor() as cursor:
            cursor.execute("""
                SELECT *
                FROM gold_fixtures
                ORDER BY kickoff_at DESC
            """)

            fixtures = cursor.fetchall()

        return {
            "count": len(fixtures),
            "fixtures": fixtures
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Database error: {str(e)}"
        )


@app.get("/api/players")
def get_players(
    sort: str = Query("-goals", description="Field to sort by; prefix with '-' for descending"),
    team_id: str | None = Query(None, description="Filter by team"),
    search: str | None = Query(None, description="Search by player name"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0)
):

    raw_sort = sort or "goals"
    descending = raw_sort.startswith("-")
    sort_field = raw_sort.lstrip("-")

    if sort_field not in PLAYER_SORT_FIELDS:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Invalid sort field '{sort_field}'. "
                f"Allowed: {', '.join(sorted(PLAYER_SORT_FIELDS))}"
            )
        )

    direction = "DESC" if descending else "ASC"

    where = []
    params = []

    if team_id:
        where.append("team_id = %s")
        params.append(team_id)

    if search:
        like = f"%{search}%"
        where.append(
            "(known_as LIKE %s OR first_name LIKE %s OR last_name LIKE %s)"
        )
        params.extend([like, like, like])

    where_sql = f"WHERE {' AND '.join(where)}" if where else ""

    try:
        with db_cursor() as cursor:
            cursor.execute(
                f"SELECT COUNT(*) AS total FROM gold_player_stats {where_sql}",
                tuple(params)
            )
            total = cursor.fetchone()["total"]

            cursor.execute(
                f"""
                SELECT *
                FROM gold_player_stats
                {where_sql}
                ORDER BY {sort_field} {direction}, player_id
                LIMIT %s OFFSET %s
                """,
                tuple(params) + (limit, offset)
            )

            players = cursor.fetchall()

        return {
            "count": len(players),
            "total": total,
            "limit": limit,
            "offset": offset,
            "sort": f"{'-' if descending else ''}{sort_field}",
            "players": players
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Database error: {str(e)}"
        )


@app.get("/api/players/{player_id}")
def get_player_details(player_id: str):

    try:
        with db_cursor() as cursor:
            cursor.execute("""
                SELECT *
                FROM gold_player_stats
                WHERE player_id = %s
                ORDER BY season DESC
                LIMIT 1
            """, (player_id,))

            player = cursor.fetchone()

        if not player:
            raise HTTPException(
                status_code=404,
                detail="Player not found"
            )

        return player

    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Database error: {str(e)}"
        )


if FRONTEND_DIR.is_dir():
    app.mount(
        "/",
        StaticFiles(directory=str(FRONTEND_DIR), html=True),
        name="frontend",
    )

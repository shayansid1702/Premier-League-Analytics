from contextlib import contextmanager

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from backend.database import get_db_connection

app = FastAPI(
    title="Premier League Analytics API",
    description="Backend API for Premier League Analytics",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500",
        "http://127.0.0.1:8080",
        "http://localhost:8080"
    ],
    allow_credentials=True,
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
    return {
        "message": "Welcome to Premier League Analytics API",
        "status": "Running"
    }


@app.get("/api/standings")
def get_standings():

    try:
        with db_cursor() as cursor:
            cursor.execute("""
                SELECT *
                FROM gold_standings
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
def get_teams():

    try:
        with db_cursor() as cursor:
            cursor.execute("""
                SELECT team_id, team_name, short_name, position
                FROM gold_standings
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
def get_team_details(team_id: str):

    try:
        with db_cursor() as cursor:
            cursor.execute("""
                SELECT *
                FROM gold_standings
                WHERE team_id = %s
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

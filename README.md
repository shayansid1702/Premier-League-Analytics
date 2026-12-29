# Premier League Analytics

An end-to-end Premier League analytics project: an automated data pipeline, a
MySQL warehouse, a FastAPI backend and a modern dark football analytics web app.

The project follows a **medallion architecture** (bronze → silver → gold) and is
orchestrated with **Apache Airflow**. Everything runs locally or with Docker.

---

## Features

| Area | What it does |
|------|--------------|
| Layout | Shared dark navy design with purple and neon-green accents, a collapsible sidebar and responsive navigation |
| League Table | Homepage standings with season selector: position, team crest and name, Played, Won, Drawn, Lost, Goals For, Goals Against, Goal Difference and Points; Champions League, Europa League and relegation zones highlighted; clickable team names |
| Fixtures & Results | Chronological match-card timeline anchored on the current/upcoming fixtures: scroll up for previous results and down for next fixtures. Cards show home/away crests, score or VS, date/time (UTC), status and derived matchweek; filter by matchweek, team and match status |
| Team Statistics | Team selector showing crest, league position, played, W/D/L, goals scored, goals conceded, goal difference, total points and recent form badges, plus the club's fixtures and squad |
| Player Statistics | Paginated table with Player, Team, Goals, Assists, Yellow cards and Red cards; player search, team filter and sortable columns |
| Player details | Full season stat sheet including per-90 and expected-goal metrics |
| Pipeline | Extract → transform → load for standings, fixtures and player stats (Bronze → Silver → Gold) |
| Airflow | Daily DAG runs each pipeline in the right order |
| Docker | MySQL, FastAPI, nginx frontend and Airflow, started with one command |

---

## Architecture

```
                 Premierlytics API
                        |
                        v
   data/bronze/*.json  (raw API responses)
                        |
                        v
   data/silver/*.csv   (cleaned, flattened tables)
                        |
                        v
   MySQL: standings, fixtures, players, player_stats
                        |
                        v
   Gold views: gold_standings, gold_fixtures, gold_player_stats
                        |
                        v
   FastAPI (backend/)  ->  static frontend (frontend/)
                        |
                        v
   Apache Airflow orchestrates the whole pipeline daily
```

---

## Tech stack

- **Python 3.12**, pandas, requests
- **MySQL 8** with SQL views for the gold layer
- **FastAPI** + Uvicorn
- **Vanilla JavaScript**, HTML and custom CSS (no chart libraries)
- **Apache Airflow 2.10** (Docker, LocalExecutor, PostgreSQL metadata DB)
- **Docker Compose**, nginx
- **GitHub Actions** for CI and container publishing

---

## Project structure

```
.
├── backend/                  FastAPI application
│   ├── database.py           MySQL connection helper
│   ├── main.py               API endpoints
│   └── Dockerfile
├── frontend/                 Static website (no charts, no KPI cards)
│   ├── index.html            League Table (homepage)
│   ├── fixtures.html/js      Fixtures & Results (match cards + filters)
│   ├── team.html/js          Team Statistics, fixtures & squad
│   ├── players.html/js       Player Statistics (search, filter, sort, pagination)
│   ├── player.html/js        Player details
│   ├── config.js             API base URL
│   ├── team-logo.js          Club logo mappings
│   ├── common.js             Shared layout, sidebar and reusable UI helpers
│   ├── style.css             Dark responsive UI theme
│   ├── nginx.conf
│   └── Dockerfile
├── db/init.sql               Full schema (tables + gold views)
├── airflow/
│   ├── dags/premier_league_pipeline.py
│   ├── requirements-pipeline.txt
│   ├── Dockerfile
│   └── logs/
├── data/
│   ├── bronze/               Raw JSON (generated, git-ignored)
│   └── silver/               Clean CSV (generated, git-ignored)
├── .github/workflows/        CI and image publishing
├── docker-compose.yml
├── requirements.txt
├── .env.example
└── pipeline scripts (get_*, transform_*, load_*)
```

---

## Quick start (local)

### 1. Prerequisites

- Python 3.12+
- MySQL 8 running locally
- The Premierlytics API key

### 2. Configure the environment

```bash
cp .env.example .env
# edit .env with your API key and MySQL password
```

> `.env` is git-ignored. Never commit real credentials.

### 3. Create the database schema

```bash
mysql -u root -p < db/init.sql
```

This creates the `premier_league_analytics` database, the four tables and the
three gold views. It is safe to re-run.

### 4. Install dependencies

```bash
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS / Linux
pip install -r requirements.txt
```

### 5. Load data

Run the pipelines (each one is extract → transform → load):

```bash
# Standings
python get_season_standing.py
python transform_standings.py
python load_standings.py

# Fixtures
python extract_features.py
python transform_features.py
python load_fixtures.py

# Players
python get_player_stats.py
python transform_player_stats.py
python load_player_stats.py
```

### 6. Start the API

Run from the repository root so `backend.database` imports correctly:

```bash
uvicorn backend.main:app --reload
```

- API: http://127.0.0.1:8000
- Interactive docs: http://127.0.0.1:8000/docs

### 7. Serve the frontend

```bash
python -m http.server 5500 --directory frontend
```

Open http://127.0.0.1:5500. CORS in the API already allows port 5500.

---

## Run everything with Docker

```bash
docker compose up --build -d
```

| Service | URL |
|---------|-----|
| Dashboard | http://localhost:8080 |
| API docs | http://localhost:8000/docs |
| Airflow | http://localhost:8081 (admin / admin) |
| MySQL | `localhost:3307` (root / value of `DB_PASSWORD`) |

Notes:

- The frontend nginx container proxies `/api` to the API container, so the
  dashboard works with no hard-coded host.
- MySQL runs on host port **3307** to avoid clashing with a local MySQL on 3306.
- The Airflow DAG is created **paused**. Open Airflow, unpause
  `premier_league_pipeline` and trigger it once to populate the database.
- Airflow runs the pipeline with the repository mounted at `/opt/airflow/repo`.
- Every host port can be changed in `.env` (`FRONTEND_PORT`, `API_PORT`,
  `AIRFLOW_PORT`, `MYSQL_PORT`). If the local dev API is already using 8000,
  stop it first or set `API_PORT=8002` before `docker compose up`.

Stop everything:

```bash
docker compose down          # keep data
docker compose down -v       # also delete volumes
```

---

## Airflow DAG

`airflow/dags/premier_league_pipeline.py` runs three independent chains:

```
standings: get_season_standing → transform_standings → load_standings
fixtures:  extract_features   → transform_features   → load_fixtures
players:   get_player_stats   → transform_player_stats → load_player_stats
```

- Schedule: daily at 06:00 UTC
- Retries: 2, with a 2-minute delay
- Max active runs: 1

Database credentials and the API key are passed to the containers through
`docker-compose.yml` (values taken from `.env`).

---

## API reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | Health / welcome message |
| GET | `/api/standings` | League table from `gold_standings` |
| GET | `/api/teams` | Team list (for filters) |
| GET | `/api/teams/{team_id}` | One team's league statistics |
| GET | `/api/teams/{team_id}/players` | Squad statistics for a team |
| GET | `/api/fixtures` | All fixtures and results |
| GET | `/api/players` | Player leaderboard |
| GET | `/api/players/{player_id}` | One player's season statistics |

`GET /api/players` query parameters:

| Parameter | Default | Description |
|-----------|---------|-------------|
| `sort` | `-goals` | Any total/per-90 field; prefix `-` for descending |
| `team_id` | – | Filter by team |
| `search` | – | Search by player name |
| `limit` | `50` | Page size (1–200) |
| `offset` | `0` | Pagination offset |

Example:

```
GET /api/players?sort=-xg&team_id=tem_1sb7mfzawbb829m805vvrt0g9z&limit=10
```

---

## Data model

| Table | Grain | Key |
|-------|-------|-----|
| `standings` | One row per team | `team_id` |
| `fixtures` | One row per fixture | `fixture_id` |
| `players` | One row per player | `player_id` |
| `player_stats` | One row per player per season | `player_id`, `competition_season_id` |

Views add derived analytics:

- `gold_standings`: win percentage, goals per match
- `gold_fixtures`: match date/time, result
- `gold_player_stats`: player + team join, goals + assists

---

## GitHub Actions

- **CI** (`.github/workflows/ci.yml`): compiles the Python code, builds the API
  and frontend images, and validates the Compose file on every push/PR.
- **Publish** (`.github/workflows/publish.yml`): builds and pushes the API and
  frontend images to GitHub Container Registry (GHCR) on `main` and version
  tags.

To publish this project to GitHub:

```bash
git init
git add .
git commit -m "Premier League Analytics: full pipeline, API, dashboard, Airflow and Docker"
git branch -M main
git remote add origin https://github.com/<your-user>/<your-repo>.git
git push -u origin main
```

---

## Security notes

- `.env` is git-ignored; only `.env.example` is committed.
- If a real API key or database password was ever committed or shared, rotate it.
- The Compose setup exposes MySQL on `3307` for convenience. Do not expose it
  publicly in production.

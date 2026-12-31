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
| Pipeline | Incremental extract → transform → validate → load for standings, fixtures and player stats (Bronze → Silver → Gold) with stable-ID upserts, transactional watermarks and rejected-record handling |
| Data quality | Reusable validation module with critical/warning classification, MySQL quality logs, run status logs and inspection SQL scripts |
| Airflow | Daily 06:00 UTC DAG with ordered pipeline chains, retries/backoff, overlap protection, manual triggers and structured failure logging |
| Docker | MySQL, FastAPI, nginx frontend and Airflow, started with one command |
| Tests | Pytest unit, FastAPI endpoint, ETL transformation, data-quality and MySQL integration tests, run in CI against a MySQL service |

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
   Validation rules ---> data/rejected/*.json (critical row rejects)
                        |
                        v
   MySQL: standings, fixtures, players, player_stats
          + etl_watermarks (incremental load state)
          + etl_run_logs (execution status and counts)
          + data_quality_logs (validation warnings, rejects, fatal errors)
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

- **Python 3.12**, pandas, requests, pytest
- **MySQL 8** with SQL views for the gold layer, versioned migrations, watermarks, run logs and data-quality logs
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
├── pipeline/                 Shared incremental ETL package
│   ├── config.py             Environment/season configuration
│   ├── api_client.py         Retrying Premierlytics HTTP client
│   ├── extractors.py         Cursor-paginated extraction
│   ├── transformers.py       Bronze -> Silver transformations
│   ├── validation.py         Reusable validation rules and critical/warning classification
│   ├── run_logging.py        MySQL run status and validation-result persistence
│   ├── loaders.py            Diff + MySQL upserts in transactions
│   ├── watermarks.py         Watermark reads and advances
│   ├── tables.py             Table schemas and value normalization
│   ├── artifacts.py          Run IDs, manifests, CSV/JSON and rejected-record artifacts
│   ├── migrations.py         Checksum-verified migration runner
│   ├── runner.py             Stage orchestration, validation and failure logging
│   └── cli.py                `python -m pipeline.cli` entry point
├── db/
│   ├── init.sql              Baseline schema
│   ├── migrations/           Versioned SQL migrations and manual rollbacks
│   └── queries/              Inspection SQL for runs, quality results and rejects
├── scripts/apply_migrations.py
├── tests/                    Pytest suite with isolated MySQL tests
├── data/
│   ├── bronze/               Raw JSON (generated, git-ignored)
│   ├── silver/               Clean CSV (generated, git-ignored)
│   ├── rejected/             Rejected records JSON (generated, git-ignored)
│   └── manifests/            Run manifests and stage pointers (git-ignored)
├── .github/workflows/        CI and image publishing
├── docker-compose.yml
├── requirements.txt
├── requirements-dev.txt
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

### 3. Create the baseline database schema

```bash
mysql -u root -p < db/init.sql
```

This creates the `premier_league_analytics` database, the four Silver tables
and the three gold views. It is safe to re-run, including on an existing
database.

### 4. Install dependencies

```bash
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS / Linux
pip install -r requirements.txt
```

For the test suite, also install:

```bash
pip install -r requirements-dev.txt
```

### 5. Apply database migrations

```bash
python scripts/apply_migrations.py
# or: python -m pipeline.cli migrate
```

Migrations are applied in filename order and recorded in `schema_migrations`
with a checksum, so rerunning the command is safe and skips already-applied
migrations. `db/init.sql` defines the latest baseline schema for fresh
databases (season-aware composite standings key, logging tables and
season-team player snapshots); migrations already folded into that baseline are
recorded without replaying their `ALTER` statements, while older databases are
upgraded normally. Migration `001_phase2_incremental` adds `etl_watermarks`,
makes standings season-aware (`competition_season_id`, `season`, composite
primary key `(team_id, competition_season_id)`) and updates `gold_standings`;
existing standings rows are backfilled before the new key is enforced.
Migration `002_phase3_data_quality` adds `etl_run_logs` and
`data_quality_logs`. Migration `003_player_season_team` adds `team_name` and
`team_short_name` to `player_stats`, backfills existing rows from the matching
standings/current data, and updates `gold_player_stats` to read the season team
snapshot instead of the player's current dimension team.

### 6. Load data

Run the pipelines (each one is extract → transform → load):

```bash
# Standings (optionally pass --season-id to load a specific/historical season)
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

Or run complete pipelines with the CLI:

```bash
python -m pipeline.cli run standings
python -m pipeline.cli run fixtures
python -m pipeline.cli run players
python -m pipeline.cli run all
```

How incremental loading works:

- Extract writes an immutable Bronze payload named with a unique run ID and
  updates `data/manifests/latest_<pipeline>_extract.json`.
- Transform writes an immutable Silver CSV plus the canonical
  `data/silver/*_clean.csv`, then updates the manifest and stage pointer.
- Extract validates pagination on every page (fixtures and player stats): a
  missing/malformed pagination object, missing next cursor, repeated cursor or
  cursor cycle raises `ApiError` before Bronze is written or the latest pointer
  is moved. The Airflow task exits non-zero and retries; no partial dataset is
  saved.
- Load validates transformed rows, logs classification results, and rejects
  rows with critical validation failures before any database write. It also
  requires paginated extracts to prove they reached the final page. Accepted
  rows are compared with MySQL using stable API identifiers — see
  [Data model](#data-model) — and only new or changed rows are upserted.
- Rows missing from a later snapshot are never deleted, so historical results
  remain intact and corrected scores/statuses are accepted.
- The `etl_watermarks` row is updated inside the same MySQL transaction as the
  data upserts. Any failure rolls both back; the watermark only advances after
  a successful commit and never moves backwards.
- `SEASON_ID` (from `.env`) selects the season extracted. `PIPELINE_DATA_DIR`
  can override the default `data/` directory.

### 7. Start the API

Run from the repository root so `backend.database` imports correctly:

```bash
uvicorn backend.main:app --reload
```

- API: http://127.0.0.1:8000
- Interactive docs: http://127.0.0.1:8000/docs

### 8. Serve the frontend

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
- Apply migrations to the Docker MySQL database after startup (and before
  running the updated pipeline on an existing volume):

  ```bash
  docker compose exec -T airflow-scheduler python /opt/airflow/repo/scripts/apply_migrations.py
  ```

  The Compose MySQL entrypoint only runs `db/init.sql` on a fresh volume, so
  this migration command is required once for a new volume as well.
- The Airflow DAG is created **paused**. Apply migrations first, then open
  Airflow, unpause `premier_league_pipeline` and trigger it once to populate the
  database (details in [Airflow DAG](#airflow-dag)).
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

## Deploy to Railway

The root `Dockerfile` builds one production image that serves the FastAPI API,
the static website (same origin, so no nginx container is needed), and the ETL
scripts. Railway needs two services plus its managed MySQL database.

### 1. Create the project and MySQL

1. Push this repository to GitHub (`main`).
2. In Railway, choose **New Project → Deploy from GitHub repo** and select the
   repository. Name this service `web`.
3. Add **MySQL** to the project (`+ New → Database → MySQL`). Leave its
   connection variables as Railway creates them.

### 2. Configure the `web` service

- **Build:** Railway auto-detects the root `Dockerfile`.
- **Healthcheck path:** `/health` (Settings → Deploy).
- **Variables:**

  | Variable | Value |
  |----------|-------|
  | `MYSQL_URL` | `${{MySQL.MYSQL_URL}}` (use your MySQL service's name if different) |
  | `PREMIERLYTICS_API_KEY` | your Premierlytics API key |
  | `SEASON_ID` | optional; defaults to the configured current season |

- **Networking:** click **Generate Domain**. The homepage loads at the root URL.
- Do not set `PORT`; Railway injects it and the container listens on it.

On startup the app waits for MySQL, creates the baseline schema if the database
is fresh, applies all pending migrations, and (on Railway, when `standings` is
empty) runs the initial ETL load in the background. Set `AUTO_BOOTSTRAP=false`
if you want to disable that first load. `DB_HOST` / `DB_PORT` / `DB_USER` /
`DB_PASSWORD` / `DB_NAME` are still supported for non-Railway environments, and
`MYSQL_URL` or `DATABASE_URL` is parsed automatically.

### 3. Daily updates

On Railway, the `web` service automatically runs all three ETL pipelines every
day at **06:00 UTC** (11:30 IST). The schedule is handled by a background thread
inside the app, so no second service or Airflow container is required:

- If the service restarts after 06:00 UTC and today's run has not happened yet,
  it catches up as soon as it is back up.
- If a run is already logged for today (for example the initial bootstrap or a
  manual run), it is not repeated.
- The schedule can be changed with `ETL_SCHEDULE_HOUR_UTC` and
  `ETL_SCHEDULE_MINUTE_UTC`.
- Set `ENABLE_SCHEDULER=false` to disable the in-app scheduler.

Optional external cron: add a second service from the same repository (root
`Dockerfile`), set **Custom Start Command** to `python scripts/run_etl.py` and
**Cron Schedule** to `0 6 * * *`, give it the same variables, and set
`ENABLE_SCHEDULER=false` on the `web` service so the ETL does not run twice.
You can trigger that service once from the Railway dashboard or with
`railway cron run`.

Each run writes run/quality logs into MySQL, so check `etl_run_logs` and
`data_quality_logs` for the latest status. Unlike the local setup, Railway runs
the ETL directly in the web container, so Docker Desktop and Airflow do not
need to be running.

---

## Airflow DAG

`airflow/dags/premier_league_pipeline.py` defines the
`premier_league_pipeline` DAG with three independent ordered chains:

```
standings: standings_get_season_standing  → standings_transform_standings  → standings_load_standings
fixtures:  fixtures_extract_features      → fixtures_transform_features    → fixtures_load_fixtures
players:   players_get_player_stats       → players_transform_player_stats → players_load_player_stats
```

Scheduling and reliability settings:

- **Schedule:** daily at 06:00 UTC (`0 6 * * *`), with `start_date`
  2026-01-01 UTC and `catchup=False`; missed historical intervals are not
  backfilled automatically.
- **No overlapping runs:** `max_active_runs=1` and `max_active_tasks=3`. A new
  scheduled or manual run waits while a previous run is active, and the DAG run
  is cancelled after a 2-hour timeout.
- **Retries and timeouts:** every task retries twice with a 2-minute base
  delay and exponential backoff with Airflow's deterministic jitter (roughly
  2–4 minutes after the first failure, then 4–8 minutes, capped at 15 minutes)
  and a 30-minute execution timeout per attempt. `depends_on_past=False`, so a
  failed run does not block the next day's run after it has finished failing.
- **Failure handling:** a failed task blocks only the downstream tasks in its
  own chain; the other two chains continue. Failure and retry callbacks write
  structured entries to the Airflow task log, while the shared pipeline runner
  records per-run counts and quality checks in `etl_run_logs` and
  `data_quality_logs`. Failed loads roll back their transaction and do not
  advance `etl_watermarks`.
- Database credentials, season and API key are passed to the containers through
  `docker-compose.yml` (values taken from `.env`).

### Airflow setup and manual execution

1. Set `PREMIERLYTICS_API_KEY`, `DB_PASSWORD` and the other values in `.env`,
   then start the stack:

   ```bash
   docker compose up --build -d
   ```

2. Apply the database migrations once (required for watermarks and run/quality
   logging before the first DAG run):

   ```bash
   docker compose exec -T airflow-scheduler python /opt/airflow/repo/scripts/apply_migrations.py
   ```

3. Confirm the DAG imports cleanly and inspect its task graph:

   ```bash
   docker compose exec -T airflow-scheduler airflow dags list-import-errors
   docker compose exec -T airflow-scheduler airflow tasks list premier_league_pipeline --tree
   ```

4. Open http://localhost:8081 (local development login: `admin` / `admin`).
   Unpause `premier_league_pipeline`, or unpause it from the CLI:

   ```bash
   docker compose exec -T airflow-scheduler airflow dags unpause premier_league_pipeline
   ```

5. Trigger a run from the **Trigger DAG** button in the UI, or manually from
   the CLI:

   ```bash
   docker compose exec -T airflow-scheduler airflow dags trigger premier_league_pipeline
   ```

   Manual reruns are incremental and idempotent: unchanged rows are counted as
   `unchanged`, not inserted or duplicated.

6. For a local end-to-end DAG smoke test, run one logical date in-process
   using a **past** UTC timestamp (a future timestamp will wait/fail its
   execution-date dependency):

   ```bash
   docker compose exec -T airflow-scheduler airflow dags test premier_league_pipeline 2026-01-02T00:00:00+00:00
   ```

   To test one task without its dependencies and retries:

   ```bash
   docker compose exec -T airflow-scheduler airflow tasks test premier_league_pipeline standings_get_season_standing 2026-01-02
   ```

   `airflow dags test` and `airflow tasks test` run against the configured
   `DB_NAME` and `PIPELINE_DATA_DIR`. To avoid touching production data,
   override `DB_NAME` and `PIPELINE_DATA_DIR` per command and point them at a
   migrated test database and temporary data directory.

7. Inspect execution status in Airflow or MySQL:

   ```bash
   docker compose exec -T airflow-scheduler airflow dags list-runs -d premier_league_pipeline
   docker compose exec -T airflow-scheduler airflow tasks states-for-dag-run premier_league_pipeline <run_id>
   ```

   Then query run/quality history with `db/queries/inspect_etl_runs.sql` and
   `db/queries/inspect_quality_summary.sql`.

### Airflow troubleshooting

- **DAG missing or red in the UI:** run `airflow dags list-import-errors` and
  check scheduler logs with `docker compose logs airflow-scheduler`.
- **`Table '...etl_run_logs' doesn't exist`:** apply migrations first (step 2);
  the Phase 3 tables are required by every pipeline load.
- **Extract failures / HTTP 401:** verify `PREMIERLYTICS_API_KEY` is present in
  `.env`, recreate the containers after changing it, and check task logs.
- **A manual trigger stays queued:** `max_active_runs=1` prevents overlap while
  another run is active, waiting to retry, or stuck. Check
  `airflow dags list-runs -d premier_league_pipeline`; clear or mark the stale
  run in the UI before retrying.
- **`airflow dags test` appears to hang:** the logical date may be in the
  future. Cancel it and rerun with a past UTC timestamp.
- **Disable automation or roll back Phase 4:** pause the DAG in the UI or with
  `airflow dags pause premier_league_pipeline`. Revert the DAG and test files to
  restore the previous orchestration behavior; no Phase 4 database migration
  was added, so pipeline data and Phase 2/3 tables are unaffected.

---

## Testing

The suite covers five layers:

- **Unit tests** for API clients, cursor pagination, validation rules,
  transformation helpers and the Airflow DAG contract.
- **FastAPI endpoint tests** using `TestClient` for `/health`, the static
  homepage, standings, teams, team details, team players, fixtures, players
  (sorting, team filter, search, pagination and invalid query handling) and
  player details, including 404/503 responses.
- **ETL transformation tests** for fixtures, standings and players: field
  flattening, UTC conversion, deduplication, nested metadata validation, FPL
  xG preference and decimal rounding.
- **Data quality tests** for critical/warning classification, rejected-record
  persistence, run logging and aborting loads when every row is rejected.
- **Database integration tests** for incremental/idempotent loads, watermark
  transactions, migrations and schema/view checks.

Tests use real MySQL but create a uniquely named temporary database
(`premier_league_analytics_test_<id>`), apply the baseline schema and
migrations, then drop it. They never read or write the database configured in
`DB_NAME` as production data. MySQL must be reachable using the `DB_*`
settings in `.env`.

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

`requirements-dev.txt` includes the runtime requirements plus `pytest` and
`httpx2` (used by Starlette's `TestClient`). `pytest.ini` limits collection to
`tests/` so the legacy manual API probes in the repository root and generated
Airflow logs are not collected.

GitHub Actions runs the same command on every push to `main` and pull request.
The **Python checks and tests** job starts a `mysql:8.0` service container,
waits for its health check, sets `DB_HOST` / `DB_PORT` / `DB_USER` /
`DB_PASSWORD` / `DB_NAME`, compiles the sources and runs `pytest`; the
**Docker builds** job remains separate.

Coverage includes:

- repeated fixture loads with no duplicate rows and zero writes when unchanged
- new fixtures, corrected scores and status transitions (including
  `final` → `scheduled` clearing scores)
- omitted historical fixtures, players and standings seasons remaining intact
- transactional rollback when the watermark update fails
- extract and transform failures leaving the watermark untouched and logged
- cursor pagination guards and retryable API errors, including repeated,
  cyclic, missing and malformed cursors/pagination
- pagination failures writing no Bronze artifact or latest pointer and failing
  the extract run so Airflow can retry, for fixtures and player stats
- incomplete-pagination manifests aborting the load before MySQL writes
- multi-season standings retention and idempotent player/stats loads
- player transfers across seasons retaining the season-specific team in
  `player_stats`, `gold_player_stats` and API responses
- migration backfill, schema shape, idempotent reruns and rollback SQL for
  phases 2, 3 and 6
- validation rules: duplicate fixture IDs and player-season records rejected,
  missing team IDs rejected, negative goals/points and invalid positions/scores
  rejected, accepted null scores for unfinished fixtures, warnings accepted
  with a log entry and all-rejected loads aborted
- rejected records kept out of Silver/Gold, logged with raw payloads and
  written to `data/rejected/*.json`
- every pipeline run recording status, stage, counts and failure details in
  `etl_run_logs`, including extract/transform/load/validation failures
- inspection SQL scripts in `db/queries/` returning run, quality, rejected and
  critical-failure rows
- Airflow DAG contract checks for the daily UTC schedule, overlap limits,
  retry/backoff and timeout settings, the nine-task dependency graph and
  structured failure/retry callbacks
- backend standings API with and without the season migration, `/api/seasons`,
  fresh-baseline migration recording, and HTTP endpoint tests for all API
  routes and static frontend serving

---

## API reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | Homepage (static frontend; JSON welcome message if frontend is absent) |
| GET | `/health` | Health check (`200` when MySQL is reachable, `503` otherwise) |
| GET | `/api/seasons` | Available season labels from standings and fixtures, newest first |
| GET | `/api/standings` | League table from `gold_standings`; optional `season` query |
| GET | `/api/teams` | Team list; optional `season` query |
| GET | `/api/teams/{team_id}` | One team's league statistics; optional `season` query |
| GET | `/api/teams/{team_id}/players` | Squad statistics for a team |
| GET | `/api/fixtures` | All fixtures and results |
| GET | `/api/players` | Player leaderboard |
| GET | `/api/players/{player_id}` | One player's season statistics |

`season` is a season label such as `2026-27`. When omitted, standings, teams
and team details default to the latest loaded season. The homepage season
selector populates its options from `/api/seasons` and requests
`/api/standings?season=<label>` whenever the selection changes, so the table
and subtitle always reflect the same season. Before migration `001` is applied,
these endpoints fall back to the original single-season query so the existing
dashboard keeps working.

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

## Data quality and logging

Validation runs as part of the load stage, before any row is written to MySQL.
The rules live in `pipeline/validation.py` (pure functions, reusable by tests
and other callers) and are persisted by `pipeline/run_logging.py`.

### Severity and outcome

| Severity / outcome | Meaning | Effect |
|--------------------|---------|--------|
| `critical` / `rejected` | A row breaks a required rule: missing `fixture_id` or team ID (fixtures, standings and players), duplicate fixture ID or duplicate player-season/team-season key, missing kickoff, same home and away team, missing/incomplete/non-integer/negative match scores, missing standings/player keys, invalid league position (not an integer from 1 to 20), negative goals/points or other negative counts | Affected rows are rejected; other valid rows in the same run still load. Duplicate keys reject every copy, so no duplicate can reach MySQL |
| `critical` / `failed` | Dataset-level failure: all rows were rejected, pagination was incomplete (`*.incomplete_pagination`), validation itself crashed, or extract/transform/load failed | The load is aborted, the data transaction rolls back and the watermark does not advance |
| `warning` / `warning` | Suspicious but accepted: unexpected fixture status, score on a scheduled/postponed/cancelled fixture, missing team name, standings arithmetic mismatch, player season missing, `starts > appearances` | The row is accepted and loaded; the warning is logged |

Valid `null` scores for unfinished matches (for example `scheduled` or `live`)
are accepted with no issue. Pagination is complete only when extraction reached
a page with `has_more=false` and no pending `next_cursor`; the manifest carries
that proof into the load stage, which aborts with a fatal
`<pipeline>.incomplete_pagination` issue if it is missing or incomplete.
Rejected rows are excluded from the MySQL load and
therefore never reach Gold views: their details are stored in
`data_quality_logs` (`raw_payload` is JSON) and in a per-run artifact at
`data/rejected/<pipeline>_<run_id>.json`. The immutable Silver CSV artifact
still retains the transformed rows for audit and reruns.

### Run and quality tables

- `etl_run_logs`: one row per pipeline run (`run_id`), tracking `status`
  (`running`, `success`, `failed`), `current_stage`, start/finish timestamps,
  extracted/transformed/accepted/rejected/warning/critical/inserted/updated/
  unchanged counts and `error_message`. A successful load updates the row in
  the same transaction as the data and watermark; failures are recorded after
  the data transaction rolls back.
- `data_quality_logs`: one row per validation issue per run, with
  `pipeline_name`, `target_table`, `record_key`, `rule_name`, `severity`,
  `outcome`, `message`, `raw_payload` and `created_at`. It is written in its
  own transaction so diagnostics survive a failed data load.

Inspection scripts:

```bash
mysql -u root -p premier_league_analytics < db/queries/inspect_etl_runs.sql
mysql -u root -p premier_league_analytics < db/queries/inspect_quality_summary.sql
mysql -u root -p premier_league_analytics < db/queries/inspect_rejected_records.sql
mysql -u root -p premier_league_analytics < db/queries/inspect_critical_failures.sql
```

---

## Data model

| Table | Grain | Stable key |
|-------|-------|------------|
| `standings` | One row per team per season | `team_id`, `competition_season_id` |
| `fixtures` | One row per fixture | `fixture_id` |
| `players` | One row per player (current team dimension) | `player_id` |
| `player_stats` | One row per player per season, including that season's team snapshot | `player_id`, `competition_season_id` |
| `etl_watermarks` | One row per pipeline | `pipeline_name` |
| `etl_run_logs` | One row per pipeline run | `run_id` |
| `data_quality_logs` | One row per validation issue per run | `id` |
| `schema_migrations` | One row per applied migration | `version` |

Views add derived analytics:

- `gold_standings`: season fields, win percentage, goals per match
- `gold_fixtures`: match date/time, result
- `gold_player_stats`: player identity joined to each season's statistics and team snapshot (`player_stats.team_id`, `team_name`, `team_short_name`), plus goals + assists

### Migrations and rollback

Schema changes live in `db/migrations/` and are applied by
`scripts/apply_migrations.py`. `db/init.sql` is the latest baseline schema for
fresh databases; existing databases continue to be upgraded by the migration
files. Do not edit an already-applied migration; the runner verifies checksums
and will reject changes to an applied file.

Manual rollback of migration `001` (make a backup first, and ensure each team
has at most one season row — the original primary key only allows one row per
team):

```bash
mysql -u root -p premier_league_analytics < db/migrations/rollback/001_phase2_incremental_down.sql
```

The rollback drops `etl_watermarks`, restores the original `standings` key and
view, and removes the migration record. Generated Bronze/Silver/Manifest files
can be deleted separately if needed; they are not removed by the SQL rollback.

Manual rollback of migration `002` (make a backup first; this drops the run and
validation logs):

```bash
mysql -u root -p premier_league_analytics < db/migrations/rollback/002_phase3_data_quality_down.sql
```

Manual rollback of migration `003` (make a backup first; historical rows will
again display the current team from `players`):

```bash
mysql -u root -p premier_league_analytics < db/migrations/rollback/003_player_season_team_down.sql
```

When rolling back multiple migrations, apply later migrations first (`003`,
then `002`, then `001`). Generated rejected-record files in `data/rejected/`
are not removed by the SQL rollback.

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

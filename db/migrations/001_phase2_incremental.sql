-- Phase 2: incremental ETL state and season-aware standings.
--
-- Safe to apply to the existing database created by db/init.sql.
-- Existing standings rows are backfilled from the latest loaded player_stats
-- season (with the current 2026-27 season as a fallback if no stats exist).

CREATE TABLE IF NOT EXISTS etl_watermarks (
    pipeline_name   VARCHAR(50)  NOT NULL,
    watermark_utc   DATETIME(6)  NOT NULL,
    last_run_id     VARCHAR(64)  NOT NULL,
    source_as_of    DATETIME(6)  NULL,
    updated_at      TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (pipeline_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

ALTER TABLE standings
    ADD COLUMN competition_season_id VARCHAR(100) NULL AFTER team_id,
    ADD COLUMN season VARCHAR(20) NULL AFTER competition_season_id;

UPDATE standings AS s
LEFT JOIN (
    SELECT competition_season_id, season
    FROM player_stats
    WHERE competition_season_id IS NOT NULL
    ORDER BY season DESC, competition_season_id DESC
    LIMIT 1
) AS latest ON 1 = 1
SET
    s.competition_season_id = COALESCE(latest.competition_season_id, 'csn_5scye4v3h0a9ea5f629c0sbr0k'),
    s.season = COALESCE(latest.season, '2026-27')
WHERE s.competition_season_id IS NULL OR s.season IS NULL;

ALTER TABLE standings
    MODIFY COLUMN competition_season_id VARCHAR(100) NOT NULL,
    MODIFY COLUMN season VARCHAR(20) NOT NULL,
    DROP PRIMARY KEY,
    ADD PRIMARY KEY (team_id, competition_season_id),
    ADD KEY idx_standings_season_position (competition_season_id, position);

CREATE INDEX idx_fixtures_season_kickoff ON fixtures (season, kickoff_at);

CREATE OR REPLACE VIEW gold_standings AS
SELECT
    s.team_id,
    s.competition_season_id,
    s.season,
    s.position,
    s.team_name,
    s.short_name,
    s.played,
    s.won,
    s.drawn,
    s.lost,
    s.goals_for,
    s.goals_against,
    s.goal_difference,
    s.points,
    ROUND((s.won / NULLIF(s.played, 0)) * 100, 2) AS win_percentage,
    ROUND(s.goals_for / NULLIF(s.played, 0), 2) AS goals_per_match,
    s.form
FROM standings s;

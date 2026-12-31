-- Manual rollback for Phase 2 migration 001.
-- Run only after stopping writers and confirming standings has at most one
-- competition season per team_id (the old primary key cannot hold history).
-- Make a backup first.

DROP INDEX idx_fixtures_season_kickoff ON fixtures;

CREATE OR REPLACE VIEW gold_standings AS
SELECT
    s.team_id,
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

ALTER TABLE standings
    DROP INDEX idx_standings_season_position,
    DROP PRIMARY KEY,
    ADD PRIMARY KEY (team_id),
    DROP COLUMN season,
    DROP COLUMN competition_season_id;

DROP TABLE IF EXISTS etl_watermarks;

DELETE FROM schema_migrations WHERE version = '001_phase2_incremental';

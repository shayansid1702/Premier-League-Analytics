-- Premier League Analytics - full database schema
-- Reproduces the local database, including the gold-layer views.
-- Used automatically by the MySQL Docker container (docker-entrypoint-initdb.d).

CREATE DATABASE IF NOT EXISTS premier_league_analytics
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_0900_ai_ci;

USE premier_league_analytics;

-- ---------------------------------------------------------------------------
-- Silver tables
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS standings (
    position      INT DEFAULT NULL,
    team_id       VARCHAR(100) NOT NULL,
    team_name     VARCHAR(100) DEFAULT NULL,
    short_name    VARCHAR(10)  DEFAULT NULL,
    played        INT DEFAULT NULL,
    won           INT DEFAULT NULL,
    drawn         INT DEFAULT NULL,
    lost          INT DEFAULT NULL,
    goals_for     INT DEFAULT NULL,
    goals_against INT DEFAULT NULL,
    goal_difference INT DEFAULT NULL,
    points        INT DEFAULT NULL,
    form          VARCHAR(50) DEFAULT NULL,
    updated_at    TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (team_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS fixtures (
    fixture_id   VARCHAR(100) NOT NULL,
    season       VARCHAR(20)  DEFAULT NULL,
    home_team_id VARCHAR(100) DEFAULT NULL,
    home_team    VARCHAR(100) DEFAULT NULL,
    away_team_id VARCHAR(100) DEFAULT NULL,
    away_team    VARCHAR(100) DEFAULT NULL,
    kickoff_at   DATETIME DEFAULT NULL,
    status       VARCHAR(30) DEFAULT NULL,
    home_score   INT DEFAULT NULL,
    away_score   INT DEFAULT NULL,
    updated_at   TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (fixture_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS players (
    player_id    VARCHAR(100) NOT NULL,
    known_as     VARCHAR(150) DEFAULT NULL,
    first_name   VARCHAR(150) DEFAULT NULL,
    last_name    VARCHAR(150) DEFAULT NULL,
    team_id      VARCHAR(100) DEFAULT NULL,
    team_name    VARCHAR(150) DEFAULT NULL,
    team_short_name VARCHAR(20) DEFAULT NULL,
    updated_at   TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (player_id),
    KEY idx_players_team (team_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS player_stats (
    player_id                  VARCHAR(100) NOT NULL,
    competition_season_id      VARCHAR(100) NOT NULL,
    team_id                    VARCHAR(100) DEFAULT NULL,
    season                     VARCHAR(20)  DEFAULT NULL,
    appearances                INT DEFAULT NULL,
    starts                     INT DEFAULT NULL,
    minutes                    INT DEFAULT NULL,
    goals                      INT DEFAULT NULL,
    assists                    INT DEFAULT NULL,
    own_goals                  INT DEFAULT NULL,
    penalties_saved            INT DEFAULT NULL,
    penalties_missed           INT DEFAULT NULL,
    yellow_cards               INT DEFAULT NULL,
    red_cards                  INT DEFAULT NULL,
    saves                      INT DEFAULT NULL,
    goals_conceded_on_pitch    INT DEFAULT NULL,
    tackles                    INT DEFAULT NULL,
    recoveries                 INT DEFAULT NULL,
    clearances_blocks_interceptions INT DEFAULT NULL,
    goals_per_90               DECIMAL(8,2) DEFAULT NULL,
    assists_per_90             DECIMAL(8,2) DEFAULT NULL,
    saves_per_90               DECIMAL(8,2) DEFAULT NULL,
    tackles_per_90             DECIMAL(8,2) DEFAULT NULL,
    recoveries_per_90          DECIMAL(8,2) DEFAULT NULL,
    clearances_blocks_interceptions_per_90 DECIMAL(8,2) DEFAULT NULL,
    xg                         DECIMAL(10,2) DEFAULT NULL,
    xa                         DECIMAL(10,2) DEFAULT NULL,
    xgc                        DECIMAL(10,2) DEFAULT NULL,
    xg_per_90                  DECIMAL(10,2) DEFAULT NULL,
    xa_per_90                  DECIMAL(10,2) DEFAULT NULL,
    updated_at                 TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (player_id, competition_season_id),
    KEY idx_player_stats_goals (goals),
    KEY idx_player_stats_assists (assists),
    KEY idx_player_stats_team (team_id),
    CONSTRAINT fk_player_stats_player
        FOREIGN KEY (player_id) REFERENCES players (player_id)
        ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- ---------------------------------------------------------------------------
-- Gold views
-- ---------------------------------------------------------------------------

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
    ROUND(s.goals_for / NULLIF(s.played, 0), 2)    AS goals_per_match,
    s.form
FROM standings s;

CREATE OR REPLACE VIEW gold_fixtures AS
SELECT
    f.fixture_id,
    f.season,
    f.home_team_id,
    f.home_team,
    f.away_team_id,
    f.away_team,
    f.kickoff_at,
    CAST(f.kickoff_at AS DATE) AS match_date,
    CAST(f.kickoff_at AS TIME) AS match_time,
    f.status,
    f.home_score,
    f.away_score,
    CASE
        WHEN f.status = 'final' AND f.home_score > f.away_score THEN f.home_team
        WHEN f.status = 'final' AND f.away_score > f.home_score THEN f.away_team
        WHEN f.status = 'final' AND f.home_score = f.away_score THEN 'Draw'
        ELSE 'Not decided'
    END AS match_result
FROM fixtures f;

CREATE OR REPLACE VIEW gold_player_stats AS
SELECT
    ps.player_id,
    p.known_as,
    p.first_name,
    p.last_name,
    ps.competition_season_id,
    ps.season,
    ps.team_id,
    p.team_name,
    p.team_short_name,
    ps.appearances,
    ps.starts,
    ps.minutes,
    ps.goals,
    ps.assists,
    (ps.goals + ps.assists) AS goal_contributions,
    ps.own_goals,
    ps.penalties_saved,
    ps.penalties_missed,
    ps.yellow_cards,
    ps.red_cards,
    ps.saves,
    ps.goals_conceded_on_pitch,
    ps.tackles,
    ps.recoveries,
    ps.clearances_blocks_interceptions,
    ps.goals_per_90,
    ps.assists_per_90,
    ps.saves_per_90,
    ps.tackles_per_90,
    ps.recoveries_per_90,
    ps.clearances_blocks_interceptions_per_90,
    ps.xg,
    ps.xa,
    ps.xgc,
    ps.xg_per_90,
    ps.xa_per_90
FROM player_stats ps
JOIN players p ON p.player_id = ps.player_id;

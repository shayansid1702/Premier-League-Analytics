-- Manual rollback for Phase 6 migration 003.
-- Make a backup first. Historical player rows will again display the current
-- team from the players dimension instead of their season snapshot.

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

ALTER TABLE player_stats
    DROP COLUMN team_short_name,
    DROP COLUMN team_name;

DELETE FROM schema_migrations WHERE version = '003_player_season_team';

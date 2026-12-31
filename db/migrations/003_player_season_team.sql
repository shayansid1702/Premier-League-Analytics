-- Phase 6: keep the team snapshot with each player-season statistics record.
--
-- Existing rows are backfilled from the standings row for the same team and
-- competition season, then from the current player dimension only when the
-- team_id still matches. The gold view no longer mixes season team_id with the
-- current team name from the players dimension.

ALTER TABLE player_stats
    ADD COLUMN team_name VARCHAR(150) NULL AFTER team_id,
    ADD COLUMN team_short_name VARCHAR(20) NULL AFTER team_name;

UPDATE player_stats ps
JOIN standings s
  ON s.team_id = ps.team_id
 AND s.competition_season_id = ps.competition_season_id
SET ps.team_name = COALESCE(ps.team_name, s.team_name),
    ps.team_short_name = COALESCE(ps.team_short_name, s.short_name)
WHERE ps.team_name IS NULL OR ps.team_short_name IS NULL;

UPDATE player_stats ps
JOIN standings s
  ON s.team_id = ps.team_id
SET ps.team_name = COALESCE(ps.team_name, s.team_name),
    ps.team_short_name = COALESCE(ps.team_short_name, s.short_name)
WHERE ps.team_name IS NULL OR ps.team_short_name IS NULL;

UPDATE player_stats ps
JOIN players p
  ON p.player_id = ps.player_id
 AND p.team_id = ps.team_id
SET ps.team_name = COALESCE(ps.team_name, p.team_name),
    ps.team_short_name = COALESCE(ps.team_short_name, p.team_short_name)
WHERE ps.team_name IS NULL OR ps.team_short_name IS NULL;

CREATE OR REPLACE VIEW gold_player_stats AS
SELECT
    ps.player_id,
    p.known_as,
    p.first_name,
    p.last_name,
    ps.competition_season_id,
    ps.season,
    ps.team_id,
    ps.team_name,
    ps.team_short_name,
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

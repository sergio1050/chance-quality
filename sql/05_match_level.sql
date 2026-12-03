CREATE OR REPLACE TABLE match_level AS
WITH team_shots AS (
  SELECT
    s.match_id,
    s.team_name,
    CAST(COUNT(*) AS INTEGER) AS shots,
    SUM(x.xg) AS xg
  FROM shot_mart s
  JOIN shot_xg x USING (event_id)
  GROUP BY s.match_id, s.team_name
)
SELECT
  m.match_id,
  m.competition_id,
  m.season_id,
  m.competition_name,
  m.season_name,
  m.match_date,
  m.competition_stage,
  m.home_team_name,
  m.away_team_name,
  m.home_score,
  m.away_score,
  m.result,
  m.split,
  COALESCE(h.shots, 0) AS home_shots,
  COALESCE(a.shots, 0) AS away_shots,
  COALESCE(h.xg, 0) AS home_xg,
  COALESCE(a.xg, 0) AS away_xg,
  COALESCE(h.shots, 0) - COALESCE(a.shots, 0) AS shot_diff,
  COALESCE(h.xg, 0) - COALESCE(a.xg, 0) AS xg_diff
FROM matches m
LEFT JOIN team_shots h
  ON h.match_id = m.match_id AND h.team_name = m.home_team_name
LEFT JOIN team_shots a
  ON a.match_id = m.match_id AND a.team_name = m.away_team_name;

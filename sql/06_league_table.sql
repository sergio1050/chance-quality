-- Training leagues only. xPTS is attached from the xG-difference model.
CREATE OR REPLACE TABLE league_table AS
WITH sides AS (
  SELECT
    m.competition_id,
    m.competition_name,
    m.season_name,
    m.split,
    m.home_team_name AS team,
    m.home_score AS goals_for,
    m.away_score AS goals_against,
    m.home_xg AS xg_for,
    m.away_xg AS xg_against,
    m.home_shots AS shots_for,
    m.away_shots AS shots_against,
    CASE
      WHEN m.result = 'home_win' THEN 3
      WHEN m.result = 'draw' THEN 1
      ELSE 0
    END AS points,
    x.home_xpts AS xpts
  FROM match_level m
  JOIN match_xpts x USING (match_id)
  WHERE m.split = 'train'

  UNION ALL

  SELECT
    m.competition_id,
    m.competition_name,
    m.season_name,
    m.split,
    m.away_team_name AS team,
    m.away_score AS goals_for,
    m.home_score AS goals_against,
    m.away_xg AS xg_for,
    m.home_xg AS xg_against,
    m.away_shots AS shots_for,
    m.home_shots AS shots_against,
    CASE
      WHEN m.result = 'away_win' THEN 3
      WHEN m.result = 'draw' THEN 1
      ELSE 0
    END AS points,
    x.away_xpts AS xpts
  FROM match_level m
  JOIN match_xpts x USING (match_id)
  WHERE m.split = 'train'
)
SELECT
  competition_id,
  competition_name,
  season_name,
  split,
  team,
  CAST(COUNT(*) AS INTEGER) AS played,
  CAST(SUM(points) AS INTEGER) AS points,
  CAST(SUM(goals_for) AS INTEGER) AS goals_for,
  CAST(SUM(goals_against) AS INTEGER) AS goals_against,
  CAST(SUM(goals_for) - SUM(goals_against) AS INTEGER) AS goal_diff,
  SUM(xg_for) AS xg_for,
  SUM(xg_against) AS xg_against,
  SUM(xg_for) - SUM(xg_against) AS xg_diff,
  CAST(SUM(shots_for) AS INTEGER) AS shots_for,
  CAST(SUM(shots_against) AS INTEGER) AS shots_against,
  SUM(xpts) AS xpts
FROM sides
GROUP BY competition_id, competition_name, season_name, split, team;

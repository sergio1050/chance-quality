CREATE OR REPLACE TABLE matches AS
SELECT
  match_id,
  competition_id,
  season_id,
  competition_name,
  season_name,
  country_name,
  match_date,
  competition_stage,
  home_team_id,
  home_team_name,
  away_team_id,
  away_team_name,
  home_score,
  away_score,
  match_status,
  split,
  CASE
    WHEN home_score > away_score THEN 'home_win'
    WHEN home_score < away_score THEN 'away_win'
    ELSE 'draw'
  END AS result
FROM raw_matches;

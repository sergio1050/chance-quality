CREATE OR REPLACE TABLE raw_matches (
  match_id BIGINT,
  competition_id INTEGER,
  season_id INTEGER,
  competition_name VARCHAR,
  season_name VARCHAR,
  country_name VARCHAR,
  match_date DATE,
  competition_stage VARCHAR,
  home_team_id BIGINT,
  home_team_name VARCHAR,
  away_team_id BIGINT,
  away_team_name VARCHAR,
  home_score INTEGER,
  away_score INTEGER,
  match_status VARCHAR,
  split VARCHAR
);

CREATE OR REPLACE TABLE raw_events (
  match_id BIGINT,
  event_id VARCHAR,
  event_index INTEGER,
  type_name VARCHAR,
  period INTEGER,
  minute INTEGER,
  team_id BIGINT,
  team_name VARCHAR,
  player_name VARCHAR,
  x DOUBLE,
  y DOUBLE,
  shot_type VARCHAR,
  shot_outcome VARCHAR,
  body_part VARCHAR,
  technique VARCHAR,
  first_time BOOLEAN,
  under_pressure BOOLEAN,
  statsbomb_xg DOUBLE,
  play_pattern VARCHAR
);

CREATE OR REPLACE TABLE season_gate (
  competition_id INTEGER,
  season_id INTEGER,
  competition_name VARCHAR,
  season_name VARCHAR,
  country_name VARCHAR,
  role VARCHAR,
  split VARCHAR,
  match_count INTEGER,
  team_count INTEGER,
  expected_matches INTEGER,
  keep BOOLEAN,
  reason VARCHAR
);

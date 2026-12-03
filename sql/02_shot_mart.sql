-- Shots only. Own-goal events are a different type and stay out, as do any
-- shot rows whose outcome or type is marked as an own goal.
CREATE OR REPLACE TABLE shot_mart AS
SELECT
  e.match_id,
  e.event_id,
  e.event_index,
  e.period,
  e.minute,
  e.team_id,
  -- A few Indian Super League event rows still use the previous club name.
  -- The match list uses the later name, so shots are counted under that name.
  CASE e.team_name
    WHEN 'ATK Mohun Bagan' THEN 'Mohun Bagan Super Giant'
    WHEN 'Hyderabad' THEN 'SC Delhi'
    ELSE e.team_name
  END AS team_name,
  e.team_name AS team_name_raw,
  e.player_name,
  e.x,
  e.y,
  e.shot_type,
  e.shot_outcome,
  e.body_part,
  e.technique,
  COALESCE(e.first_time, FALSE) AS first_time,
  COALESCE(e.under_pressure, FALSE) AS under_pressure,
  e.statsbomb_xg,
  e.play_pattern,
  CASE
    WHEN e.body_part IN ('Right Foot', 'Left Foot') THEN 'foot'
    WHEN e.body_part = 'Head' THEN 'head'
    ELSE 'other'
  END AS body_part_group,
  CASE
    WHEN e.technique IN ('Volley', 'Half Volley') THEN 'volley'
    WHEN e.technique IS NULL OR e.technique = 'Normal' THEN 'normal'
    ELSE 'other'
  END AS technique_group,
  shot_distance(e.x, e.y) AS distance,
  shot_angle(e.x, e.y) AS angle,
  COALESCE(e.shot_outcome = 'Goal', FALSE) AS is_goal,
  COALESCE(e.shot_type = 'Penalty', FALSE) AS is_penalty,
  COALESCE(e.shot_type IN ('Open Play', 'Free Kick'), FALSE) AS in_model
FROM raw_events e
WHERE e.type_name = 'Shot'
  AND e.x IS NOT NULL
  AND e.y IS NOT NULL
  AND COALESCE(e.shot_outcome, '') NOT ILIKE '%own goal%'
  AND COALESCE(e.shot_type, '') NOT ILIKE '%own goal%';

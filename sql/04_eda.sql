-- Training leagues only. Penalties sit on one spot, so they are kept out of
-- the distance and body-part rates and shown as their own situation.
CREATE OR REPLACE TABLE eda_distance AS
SELECT
  CASE
    WHEN s.distance < 6 THEN '0–6'
    WHEN s.distance < 12 THEN '6–12'
    WHEN s.distance < 18 THEN '12–18'
    WHEN s.distance < 24 THEN '18–24'
    WHEN s.distance < 30 THEN '24–30'
    ELSE '30+'
  END AS distance_bin,
  CASE
    WHEN s.distance < 6 THEN 0
    WHEN s.distance < 12 THEN 1
    WHEN s.distance < 18 THEN 2
    WHEN s.distance < 24 THEN 3
    WHEN s.distance < 30 THEN 4
    ELSE 5
  END AS bin_order,
  CAST(COUNT(*) AS INTEGER) AS shots,
  CAST(SUM(CASE WHEN s.is_goal THEN 1 ELSE 0 END) AS INTEGER) AS goals
FROM shot_mart s
JOIN matches m USING (match_id)
WHERE m.split = 'train'
  AND NOT s.is_penalty
GROUP BY 1, 2
ORDER BY bin_order;

CREATE OR REPLACE TABLE eda_body_part AS
SELECT
  s.body_part_group,
  CAST(COUNT(*) AS INTEGER) AS shots,
  CAST(SUM(CASE WHEN s.is_goal THEN 1 ELSE 0 END) AS INTEGER) AS goals
FROM shot_mart s
JOIN matches m USING (match_id)
WHERE m.split = 'train'
  AND NOT s.is_penalty
GROUP BY 1
ORDER BY shots DESC;

CREATE OR REPLACE TABLE eda_situation AS
SELECT
  COALESCE(s.shot_type, 'Unknown') AS situation,
  CAST(COUNT(*) AS INTEGER) AS shots,
  CAST(SUM(CASE WHEN s.is_goal THEN 1 ELSE 0 END) AS INTEGER) AS goals
FROM shot_mart s
JOIN matches m USING (match_id)
WHERE m.split = 'train'
GROUP BY 1
ORDER BY shots DESC;

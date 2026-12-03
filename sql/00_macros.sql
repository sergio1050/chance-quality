-- Distance to the goal centre (120, 40), in yards on the 120 by 80 pitch.
CREATE OR REPLACE MACRO shot_distance(x, y) AS
  sqrt((120 - x) * (120 - x) + (40 - y) * (40 - y));

-- Angle in radians between the posts at (120, 36) and (120, 44).
-- Penalty spot (108, 40): distance 12, cosine of the angle is 0.8.
CREATE OR REPLACE MACRO shot_angle(x, y) AS
  abs(atan2(
    (120 - x) * (44 - y) - (36 - y) * (120 - x),
    (120 - x) * (120 - x) + (36 - y) * (44 - y)
  ));

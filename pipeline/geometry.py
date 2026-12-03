"""Shot geometry on the StatsBomb 120 by 80 pitch.

Distance is yards to the goal centre (120, 40). The angle is the angle,
in radians, between the vectors to the posts at (120, 36) and (120, 44).
The penalty spot (108, 40) is 12 yards out, and the post angle there has
cosine 0.8.
"""

from __future__ import annotations

import math

from pipeline.config import GOAL_CENTRE_Y, GOAL_X, POST_Y_HIGH, POST_Y_LOW


def shot_distance(x: float, y: float) -> float:
    return math.hypot(GOAL_X - x, GOAL_CENTRE_Y - y)


def shot_angle(x: float, y: float) -> float:
    v1x = GOAL_X - x
    v1y = POST_Y_LOW - y
    v2x = GOAL_X - x
    v2y = POST_Y_HIGH - y
    cross = v1x * v2y - v1y * v2x
    dot = v1x * v2x + v1y * v2y
    return abs(math.atan2(cross, dot))

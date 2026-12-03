import math
from pathlib import Path

import duckdb
import pytest

from pipeline.geometry import shot_angle, shot_distance
from pipeline.sql_runner import run_sql

ROOT = Path(__file__).resolve().parents[1]


def test_penalty_spot_is_twelve_yards():
    assert shot_distance(108, 40) == pytest.approx(12)
    assert shot_angle(108, 40) == pytest.approx(math.acos(0.8))
    assert shot_angle(108, 40) == pytest.approx(math.atan2(96, 128))
    assert shot_angle(108, 40) > shot_angle(108, 20)


def test_sql_macro_matches_python():
    con = duckdb.connect()
    run_sql(con, ROOT / "sql" / "00_macros.sql")
    points = [(108, 40), (102, 40), (114, 30), (90, 55), (119, 40), (108, 20), (96, 40)]
    for x, y in points:
        distance, angle = con.execute(
            "SELECT shot_distance(?, ?), shot_angle(?, ?)",
            [x, y, x, y],
        ).fetchone()
        assert distance == pytest.approx(shot_distance(x, y))
        assert angle == pytest.approx(shot_angle(x, y))

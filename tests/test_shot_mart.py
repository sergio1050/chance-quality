import math
from pathlib import Path

import duckdb
import pytest

from pipeline.sql_runner import run_sql

ROOT = Path(__file__).resolve().parents[1]


def test_shot_mart_keeps_shots_and_drops_own_goals():
    con = duckdb.connect()
    run_sql(con, ROOT / "sql" / "00_macros.sql")
    run_sql(con, ROOT / "sql" / "01_raw.sql")
    con.execute(
        """
        INSERT INTO raw_events (
          match_id, event_id, event_index, type_name, period, minute,
          team_id, team_name, player_name, x, y, shot_type, shot_outcome,
          body_part, technique, first_time, under_pressure, statsbomb_xg, play_pattern
        ) VALUES
        (1, 'shot-1', 1, 'Shot', 1, 12, 10, 'Home', 'Striker', 108, 40,
         'Open Play', 'Goal', 'Right Foot', 'Normal', FALSE, FALSE, 0.76, 'Regular Play'),
        (1, 'og-for', 2, 'Own Goal For', 1, 40, 10, 'Home', NULL, 110, 40,
         NULL, NULL, NULL, NULL, FALSE, FALSE, NULL, 'Regular Play'),
        (1, 'og-against', 3, 'Own Goal Against', 1, 40, 20, 'Away', 'Defender', 10, 40,
         NULL, NULL, NULL, NULL, FALSE, FALSE, NULL, 'Regular Play'),
        (1, 'fake-og', 4, 'Shot', 1, 50, 10, 'Home', 'Striker', 100, 40,
         'Open Play', 'Own Goal', 'Right Foot', 'Normal', FALSE, FALSE, 0.1, 'Regular Play'),
        (1, 'pass-1', 5, 'Pass', 1, 10, 10, 'Home', 'Midfielder', 60, 40,
         NULL, NULL, NULL, NULL, FALSE, FALSE, NULL, 'Regular Play'),
        (1, 'no-loc', 6, 'Shot', 1, 15, 10, 'Home', 'Striker', NULL, NULL,
         'Open Play', 'Off T', 'Head', 'Normal', TRUE, TRUE, 0.02, 'From Corner'),
        (1, 'pen-1', 7, 'Shot', 1, 70, 10, 'Home', 'Striker', 108, 40,
         'Penalty', 'Goal', 'Left Foot', 'Normal', FALSE, FALSE, 0.76, 'Regular Play')
        """
    )
    run_sql(con, ROOT / "sql" / "02_shot_mart.sql")
    rows = con.execute(
        """
        SELECT event_id, distance, angle, is_goal, in_model, is_penalty, body_part_group
        FROM shot_mart
        ORDER BY event_index
        """
    ).fetchall()
    assert [row[0] for row in rows] == ["shot-1", "pen-1"]
    assert rows[0][1] == pytest.approx(12)
    assert rows[0][2] == pytest.approx(math.acos(0.8))
    assert rows[0][3] is True
    assert rows[0][4] is True
    assert rows[0][5] is False
    assert rows[0][6] == "foot"
    assert rows[1][4] is False
    assert rows[1][5] is True
    assert rows[1][6] == "foot"

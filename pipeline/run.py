"""Run the download, the SQL marts, the model, and the dashboard export."""

from __future__ import annotations

import logging

import duckdb
import pyarrow as pa

from pipeline.config import DB_PATH, EVENTS_PARQUET, INTERIM, MATCHES_PARQUET
from pipeline.download import prepare_raw
from pipeline.export import export_all
from pipeline.fit import fit_shots, score_matches
from pipeline.ingest import ingest
from pipeline.sql_runner import rows_as_dicts, run_sql_name

log = logging.getLogger("pipeline")


def _fresh_connection() -> duckdb.DuckDBPyConnection:
    INTERIM.mkdir(parents=True, exist_ok=True)
    for path in INTERIM.glob("analysis.duckdb*"):
        path.unlink()
    return duckdb.connect(str(DB_PATH))


def _load_tables(con, decisions: list[dict]) -> None:
    run_sql_name(con, "00_macros.sql")
    run_sql_name(con, "01_raw.sql")
    con.execute(
        """
        INSERT INTO raw_matches BY NAME
        SELECT * REPLACE (CAST(match_date AS DATE) AS match_date)
        FROM read_parquet(?)
        """,
        [str(MATCHES_PARQUET)],
    )
    con.execute(
        "INSERT INTO raw_events BY NAME SELECT * FROM read_parquet(?)",
        [str(EVENTS_PARQUET)],
    )
    gate = pa.table(
        {
            "competition_id": [int(item["competition_id"]) for item in decisions],
            "season_id": [int(item["season_id"]) for item in decisions],
            "competition_name": [item["competition_name"] for item in decisions],
            "season_name": [item["season_name"] for item in decisions],
            "country_name": [item["country_name"] for item in decisions],
            "role": [item["role"] for item in decisions],
            "split": [item["split"] for item in decisions],
            "match_count": [int(item["match_count"]) for item in decisions],
            "team_count": [int(item["team_count"]) for item in decisions],
            "expected_matches": [
                None if item["expected_matches"] is None else int(item["expected_matches"]) for item in decisions
            ],
            "keep": [bool(item["keep"]) for item in decisions],
            "reason": [item["reason"] for item in decisions],
        }
    )
    con.register("season_gate_arrow", gate)
    con.execute("INSERT INTO season_gate BY NAME SELECT * FROM season_gate_arrow")
    con.unregister("season_gate_arrow")
    run_sql_name(con, "02_shot_mart.sql")
    run_sql_name(con, "03_matches.sql")
    run_sql_name(con, "04_eda.sql")


def _sanity(con) -> None:
    orphans = con.execute(
        """
        SELECT COUNT(*)
        FROM shot_mart s
        JOIN matches m USING (match_id)
        WHERE s.team_name <> m.home_team_name
          AND s.team_name <> m.away_team_name
        """
    ).fetchone()[0]
    if int(orphans):
        raise RuntimeError(f"{orphans} shots do not belong to either team in the match")

    distance, x_coord, y_coord, count = con.execute(
        """
        SELECT AVG(s.distance), AVG(s.x), AVG(s.y), COUNT(*)
        FROM shot_mart s
        JOIN matches m USING (match_id)
        WHERE s.is_penalty AND m.split = 'train'
        """
    ).fetchone()
    log.info(
        "training penalties n=%s mean distance=%.3f mean location=(%.2f, %.2f)",
        count,
        distance or 0,
        x_coord or 0,
        y_coord or 0,
    )
    if int(count) >= 20 and not 11.5 <= float(distance) <= 12.5:
        raise RuntimeError(
            f"penalty distance is {float(distance):.3f}, not 12 yards. "
            "The pitch geometry or the coordinates are wrong."
        )


def _assert_league(con) -> None:
    bad = rows_as_dicts(
        con,
        """
        WITH match_points AS (
          SELECT
            competition_id,
            CASE WHEN result = 'draw' THEN 2 ELSE 3 END AS pts
          FROM match_level
          WHERE split = 'train'
        ),
        expected AS (
          SELECT competition_id, SUM(pts) AS pts
          FROM match_points
          GROUP BY 1
        ),
        actual AS (
          SELECT competition_id, SUM(points) AS pts
          FROM league_table
          GROUP BY 1
        )
        SELECT e.competition_id, e.pts AS expected_pts, a.pts AS actual_pts
        FROM expected e
        JOIN actual a USING (competition_id)
        WHERE e.pts <> a.pts
        """,
    )
    if bad:
        raise RuntimeError(f"league points do not add up: {bad}")

    short = rows_as_dicts(
        con,
        """
        SELECT competition_id, team, played
        FROM league_table
        WHERE competition_id IN (2, 12) AND played <> 38
        """,
    )
    if short:
        raise RuntimeError(f"a club does not have 38 matches: {short[:5]}")

    counts = rows_as_dicts(
        con,
        """
        SELECT competition_id, COUNT(*) AS teams
        FROM league_table
        WHERE competition_id IN (2, 12)
        GROUP BY 1
        """,
    )
    for row in counts:
        if int(row["teams"]) != 20:
            raise RuntimeError(f"competition {row['competition_id']} has {row['teams']} clubs")

    match_sum, shot_sum = con.execute(
        """
        SELECT
          (SELECT SUM(home_xg + away_xg) FROM match_level),
          (SELECT SUM(xg) FROM shot_xg)
        """
    ).fetchone()
    if abs(float(match_sum) - float(shot_sum)) > 1e-4:
        raise RuntimeError(f"match xG {match_sum} does not equal shot xG {shot_sum}")


def run(skip_download: bool = False, force_ingest: bool = False) -> dict:
    decisions = prepare_raw(skip_download=skip_download)
    ingest(decisions, force=force_ingest)
    con = _fresh_connection()
    try:
        _load_tables(con, decisions)
        _sanity(con)
        shot_artifacts = fit_shots(con)
        run_sql_name(con, "05_match_level.sql")
        match_artifacts = score_matches(con)
        run_sql_name(con, "06_league_table.sql")
        _assert_league(con)
        analysis = export_all(con, decisions, shot_artifacts, match_artifacts)
    finally:
        con.close()
    log.info("FINDING: %s", analysis["finding"]["sentence"])
    if analysis["finding"]["baseline_note"]:
        log.info(analysis["finding"]["baseline_note"])
    for league in analysis["leagues"]:
        if league.get("callout"):
            log.info("%s: %s", league["competition"], league["callout"])
    return analysis

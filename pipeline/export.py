"""Write the public analysis JSON. No shot-level rows leave this module."""

from __future__ import annotations

import json
import logging
import math
from decimal import Decimal
from pathlib import Path

import numpy as np

from pipeline.config import QUESTION, SOURCE_URL, WEB_DATA
from pipeline.narrative import (
    build_league_view,
    finding_sentence,
    left_out_lines,
    r1,
    r2,
    r3,
    r4,
    reference_sentence,
    select_stories,
    shot_readings,
)
from pipeline.sql_runner import rows_as_dicts

log = logging.getLogger("pipeline")

BANNED_PUBLIC_KEYS = {"freeze_frame", "player_name", "event_id"}


def json_safe(value):
    if isinstance(value, dict):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return None
        return value
    if hasattr(value, "isoformat") and not isinstance(value, str):
        return value.isoformat()
    return value


def _dump(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    safe = json_safe(payload)
    _assert_aggregate(safe)
    path.write_text(json.dumps(safe, indent=2, ensure_ascii=False) + "\n")


def _assert_aggregate(payload) -> None:
    found: set[str] = set()

    def walk(value) -> None:
        if isinstance(value, dict):
            for key, item in value.items():
                if key in BANNED_PUBLIC_KEYS:
                    found.add(key)
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk(payload)
    if found:
        raise RuntimeError(f"public export contains shot-level fields: {sorted(found)}")


def _round_metrics(block: dict) -> dict:
    return {
        "log_loss": r3(block["log_loss"]),
        "brier": r3(block["brier"]),
        "n": int(block["n"]),
        "goals": int(block["goals"]),
    }


def _round_optional_metrics(block: dict) -> dict:
    if not block or block.get("n") in (0, None) or block.get("log_loss") is None:
        return {"log_loss": None, "brier": None, "n": 0, "goals": 0}
    return _round_metrics(block)


def _iso_date(value) -> str:
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def _public_match(row: dict, story_ids: set[int]) -> dict:
    return {
        "match_id": int(row["match_id"]),
        "date": _iso_date(row["match_date"]),
        "competition": row["competition_name"],
        "season": row["season_name"],
        "label": f"{row['competition_name']} {row['season_name']}",
        "stage": row["competition_stage"],
        "home": row["home_team_name"],
        "away": row["away_team_name"],
        "home_score": int(row["home_score"]),
        "away_score": int(row["away_score"]),
        "home_xg": r2(row["home_xg"]),
        "away_xg": r2(row["away_xg"]),
        "home_shots": int(row["home_shots"]),
        "away_shots": int(row["away_shots"]),
        "result": row["result"],
        "split": row["split"],
        "story": int(row["match_id"]) in story_ids,
    }


def _public_story(story: dict) -> dict:
    return {
        "match_id": int(story["match_id"]),
        "date": _iso_date(story["match_date"]),
        "competition": story["competition_name"],
        "season": story["season_name"],
        "label": f"{story['competition_name']} {story['season_name']}",
        "stage": story["competition_stage"],
        "home": story["home_team_name"],
        "away": story["away_team_name"],
        "home_score": int(story["home_score"]),
        "away_score": int(story["away_score"]),
        "home_xg": r2(story["home_xg"]),
        "away_xg": r2(story["away_xg"]),
        "home_shots": int(story["home_shots"]),
        "away_shots": int(story["away_shots"]),
        "result": story["result"],
        "kicker": story["kicker"],
        "note": story["note"],
    }


def _name_note(con) -> str | None:
    pairs = con.execute(
        """
        SELECT m.competition_name, s.team_name_raw, s.team_name, COUNT(*) AS n
        FROM shot_mart s
        JOIN matches m USING (match_id)
        WHERE s.team_name <> s.team_name_raw
        GROUP BY 1, 2, 3
        ORDER BY n DESC
        """
    ).fetchall()
    if not pairs:
        return None
    details = ", ".join(f"{raw} to {canon} ({int(n)} shots)" for _comp, raw, canon, n in pairs)
    competitions = ", ".join(dict.fromkeys(comp for comp, *_rest in pairs))
    return (
        f"In {competitions}, some event rows still use an older club name. "
        f"Those shots are counted under the match-list name: {details}."
    )


def _eda_rows(rows: list[dict], label_key: str, public_key: str) -> list[dict]:
    exported = []
    for row in rows:
        shots = int(row["shots"])
        goals = int(row["goals"])
        exported.append(
            {
                public_key: row[label_key],
                "shots": shots,
                "goals": goals,
                "conversion": r3(goals / shots) if shots else 0.0,
            }
        )
    return exported


def _round_bins(bins: list[dict]) -> list[dict]:
    return [
        {
            "mean_predicted": r3(item["mean_predicted"]),
            "fraction_positive": r3(item["fraction_positive"]),
            "n": int(item["n"]),
        }
        for item in bins
    ]


def _round_curve(rows: list[dict]) -> list[dict]:
    rounded = []
    for row in rows:
        item = {
            "distance": r2(row["distance"]),
            "angle_deg": r1(row["angle_deg"]),
            "foot": r4(row["foot"]),
            "head": r4(row["head"]),
        }
        if "y" in row:
            item["y"] = r1(row["y"])
        rounded.append(item)
    return rounded


def export_all(con, decisions: list[dict], shots: dict, matches_model: dict) -> dict:
    finding = finding_sentence(
        xg_log_loss=matches_model["test"]["xg_log_loss"],
        shot_log_loss=matches_model["test"]["shot_log_loss"],
        baseline_log_loss=matches_model["test"]["baseline_log_loss"],
        se=matches_model["test"]["se"],
        n=matches_model["test"]["n"],
        competitions=matches_model["competitions"],
        by_competition=matches_model["by_competition"],
    )
    league_rows = rows_as_dicts(con, "SELECT * FROM league_table")
    grouped: dict[int, list[dict]] = {}
    for row in league_rows:
        grouped.setdefault(int(row["competition_id"]), []).append(row)
    leagues = []
    for decision in decisions:
        if not decision["keep"] or decision["split"] != "train":
            continue
        competition_id = int(decision["competition_id"])
        teams = grouped.get(competition_id, [])
        if not teams:
            raise RuntimeError(f"no league table for {decision['competition_name']}")
        highlight = "Leicester City" if competition_id == 2 else None
        leagues.append(
            build_league_view(
                decision["competition_name"],
                decision["season_name"],
                competition_id,
                teams,
                highlight,
            )
        )

    match_rows = rows_as_dicts(
        con,
        """
        SELECT *
        FROM match_level
        ORDER BY match_date, match_id
        """,
    )
    stories = [_public_story(story) for story in select_stories(match_rows)]
    story_ids = {story["match_id"] for story in stories}
    public_matches = [_public_match(row, story_ids) for row in match_rows]

    own_goal_events = int(
        con.execute(
            """
            SELECT COUNT(*)
            FROM raw_events
            WHERE type_name IN ('Own Goal For', 'Own Goal Against')
            """
        ).fetchone()[0]
    )
    outcome_own_goals = int(
        con.execute(
            """
            SELECT COUNT(*)
            FROM raw_events
            WHERE type_name = 'Shot'
              AND (
                COALESCE(shot_outcome, '') ILIKE '%own goal%'
                OR COALESCE(shot_type, '') ILIKE '%own goal%'
              )
            """
        ).fetchone()[0]
    )

    scenarios = []
    for scenario in shots["scenarios"]:
        scenarios.append(
            {
                "id": scenario["id"],
                "label": scenario["label"],
                "xg": r4(scenario["xg"]),
                "distance": r2(scenario["distance"]),
                "angle_deg": r1(scenario["angle_deg"]),
            }
        )
    features = []
    for feature in shots["features"]:
        features.append(
            {
                "name": feature["name"],
                "label": feature["label"],
                "coefficient": r3(feature["coefficient"]),
                "odds_ratio": r3(feature["odds_ratio"]),
                "dropped": bool(feature["dropped"]),
            }
        )
    heatmap = dict(shots["heatmap"])
    heatmap["values"] = [[r4(value) for value in row] for row in heatmap["values"]]

    metrics = shots["metrics"]
    rounded_shot_metrics = {
        "train": {name: _round_metrics(block) for name, block in metrics["train"].items()},
        "test": {name: _round_metrics(block) for name, block in metrics["test"].items()},
        "statsbomb_xg": _round_optional_metrics(metrics["statsbomb_xg"]),
        "model_on_statsbomb_rows": _round_optional_metrics(metrics["model_on_statsbomb_rows"]),
    }
    rates = {label: r3(value) for label, value in matches_model["baseline_rates"].items()}
    seasons = [
        {
            "competition": decision["competition_name"],
            "season": decision["season_name"],
            "role": decision["role"],
            "split": decision["split"],
            "matches": int(decision["match_count"]),
            "teams": int(decision["team_count"]),
            "expected_matches": decision["expected_matches"],
            "kept": bool(decision["keep"]),
            "reason": decision["reason"],
        }
        for decision in decisions
    ]
    train_matches = sum(item["matches"] for item in seasons if item["kept"] and item["split"] == "train")
    test_matches = sum(item["matches"] for item in seasons if item["kept"] and item["split"] == "test")
    analysis = {
        "schema": 1,
        "question": QUESTION,
        "attribution": {
            "source": "StatsBomb open data",
            "url": SOURCE_URL,
            "note": "This page publishes the analysis, not the event data.",
        },
        "finding": finding,
        "seasons": seasons,
        "shot_model": {
            "family": "logistic regression",
            "regularization": shots["regularization"],
            "dropped_features": shots["dropped_features"],
            "features": features,
            "intercept": r3(shots["intercept"]),
            "penalty": {
                "goals": shots["penalty_goals"],
                "n": shots["penalty_n"],
                "rate": r4(shots["penalty_rate"]),
            },
            "other": {
                "goals": shots["other_goals"],
                "n": shots["other_n"],
                "rate": r4(shots["other_rate"]),
            },
            "metrics": rounded_shot_metrics,
            "calibration": {name: _round_bins(bins) for name, bins in shots["calibration"].items()},
            "reference_sentence": reference_sentence(
                rounded_shot_metrics["model_on_statsbomb_rows"],
                rounded_shot_metrics["statsbomb_xg"],
            ),
            "heatmap": heatmap,
            "curves": {
                "straight": _round_curve(shots["curves"]["straight"]),
                "fixed_distance": _round_curve(shots["curves"]["fixed_distance"]),
            },
            "scenarios": scenarios,
            "readings": shot_readings(scenarios),
        },
        "match_model": {
            "test": {
                "xg_log_loss": finding["xg_log_loss"],
                "shot_log_loss": finding["shot_log_loss"],
                "baseline_log_loss": finding["baseline_log_loss"],
                "gap": finding["gap"],
                "se": finding["se"],
                "n": finding["n"],
            },
            "train": {
                "xg_log_loss": r3(matches_model["train"]["xg_log_loss"]),
                "shot_log_loss": r3(matches_model["train"]["shot_log_loss"]),
                "baseline_log_loss": r3(matches_model["train"]["baseline_log_loss"]),
                "n": int(matches_model["train"]["n"]),
            },
            "by_competition": finding["by_competition"],
            "baseline_rates": rates,
        },
        "leagues": leagues,
        "stories": stories,
        "eda": {
            "distance": _eda_rows(
                rows_as_dicts(con, "SELECT * FROM eda_distance ORDER BY bin_order"),
                "distance_bin",
                "bin",
            ),
            "body_part": _eda_rows(
                rows_as_dicts(con, "SELECT * FROM eda_body_part"),
                "body_part_group",
                "body_part",
            ),
            "situation": _eda_rows(
                rows_as_dicts(con, "SELECT * FROM eda_situation"),
                "situation",
                "situation",
            ),
        },
        "method": {
            "shot_definition": (
                "A shot is a StatsBomb shot event with a location. Blocked shots count. "
                "Own goals do not. Shot difference and xG difference are both built from that same set. "
                "Open-play shots and direct free kicks are scored by the logistic model. "
                "Penalties use the training conversion rate."
            ),
            "features_note": (
                "The logistic model uses distance to the centre of the goal, the angle between the posts, "
                "body part (head or other, against a foot baseline), first time, under pressure, and "
                "technique (volley or other, against a normal baseline). Direct free kicks use those same "
                "features. There is no separate free-kick coefficient."
            ),
            "left_out": left_out_lines(
                own_goal_events=own_goal_events,
                penalty_goals=shots["penalty_goals"],
                penalty_n=shots["penalty_n"],
                other_goals=shots["other_goals"],
                other_n=shots["other_n"],
                outcome_own_goals=outcome_own_goals,
            ),
            "baseline_rates": rates,
            "own_goal_events": own_goal_events,
            "name_note": _name_note(con),
            "train_matches": train_matches,
            "test_matches": test_matches,
            "train_shots": rounded_shot_metrics["train"]["model"]["n"],
            "test_shots": rounded_shot_metrics["test"]["model"]["n"],
        },
    }
    _dump(WEB_DATA / "analysis.json", analysis)
    _dump(WEB_DATA / "matches.json", public_matches)
    log.info("wrote %s and %s", WEB_DATA / "analysis.json", WEB_DATA / "matches.json")
    return analysis

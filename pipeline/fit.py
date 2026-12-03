"""Fit the shot model and the match-result comparison on the DuckDB marts."""

from __future__ import annotations

import logging

import numpy as np
import pyarrow as pa

from pipeline.config import FEATURE_LABELS, FEATURE_NAMES
from pipeline.model import (
    BinaryLogit,
    MatchLogit,
    ShotModel,
    assign_xg,
    baseline_log_losses,
    binary_metrics,
    build_visuals,
    calibration_bins,
    design_matrix,
    in_design_matrix,
    standard_error,
)
from pipeline.sql_runner import rows_as_dicts

log = logging.getLogger("pipeline")

SHOT_QUERY = """
SELECT
  s.event_id,
  s.match_id,
  s.team_name,
  s.shot_type,
  s.is_penalty,
  s.in_model,
  s.distance,
  s.angle,
  s.body_part_group,
  s.technique_group,
  s.first_time,
  s.under_pressure,
  s.is_goal,
  s.statsbomb_xg,
  m.split
FROM shot_mart s
JOIN matches m USING (match_id)
ORDER BY s.match_id, s.event_index
"""


def _write_arrow(con, table_name: str, table: pa.Table) -> None:
    view = f"{table_name}_arrow"
    con.register(view, table)
    con.execute(f"CREATE OR REPLACE TABLE {table_name} AS SELECT * FROM {view}")
    con.unregister(view)


def _outcomes(rows: list[dict]) -> np.ndarray:
    return np.array([1 if row["is_goal"] else 0 for row in rows], dtype=int)


def _check_in_model_flag(shots: list[dict]) -> None:
    mismatches = 0
    for row in shots:
        if bool(row["in_model"]) != in_design_matrix(row):
            mismatches += 1
    if mismatches:
        raise RuntimeError(f"SQL in_model disagrees with the design-matrix rule on {mismatches} shots")


def fit_shots(con) -> dict:
    shots = rows_as_dicts(con, SHOT_QUERY)
    if not shots:
        raise RuntimeError("shot mart is empty")
    _check_in_model_flag(shots)
    train_rows = [row for row in shots if row["split"] == "train" and in_design_matrix(row)]
    test_rows = [row for row in shots if row["split"] == "test" and in_design_matrix(row)]
    if len(train_rows) < 1000:
        raise RuntimeError(f"only {len(train_rows)} training shots in the design matrix")
    if len(test_rows) < 100:
        raise RuntimeError(f"only {len(test_rows)} test shots in the design matrix")

    features, outcomes, _names = design_matrix(train_rows)
    logit = BinaryLogit(continuous_idx=(0, 1))
    logit.fit(features, outcomes)
    if not logit.active[0] or not logit.active[1]:
        raise RuntimeError("distance or angle did not vary in training")
    dropped = [name for name, active in zip(FEATURE_NAMES, logit.active, strict=True) if not active]

    penalties = [
        row
        for row in shots
        if row["split"] == "train" and (row["is_penalty"] or row["shot_type"] == "Penalty")
    ]
    if len(penalties) < 10:
        raise RuntimeError(f"only {len(penalties)} training penalties")
    penalty_goals = sum(1 for row in penalties if row["is_goal"])
    penalty_rate = penalty_goals / len(penalties)
    if not 0 < penalty_rate < 1:
        raise RuntimeError(f"penalty conversion rate {penalty_rate} is outside (0, 1)")

    other = [
        row
        for row in shots
        if row["split"] == "train"
        and not in_design_matrix(row)
        and not (row["is_penalty"] or row["shot_type"] == "Penalty")
    ]
    other_goals = sum(1 for row in other if row["is_goal"])
    other_rate = (other_goals / len(other)) if other else float(outcomes.mean())
    if other and not 0 <= other_rate <= 1:
        raise RuntimeError(f"other-shot rate {other_rate} is outside [0, 1]")

    model = ShotModel(
        logit=logit,
        penalty_rate=float(penalty_rate),
        other_rate=float(other_rate),
        penalty_n=len(penalties),
        penalty_goals=penalty_goals,
        other_n=len(other),
        other_goals=other_goals,
    )
    values, sources = assign_xg(shots, model)
    _write_arrow(
        con,
        "shot_xg",
        pa.table(
            {
                "event_id": pa.array([row["event_id"] for row in shots], type=pa.string()),
                "xg": pa.array(values, type=pa.float64()),
                "xg_source": pa.array(sources, type=pa.string()),
            }
        ),
    )
    mart_count = con.execute("SELECT COUNT(*) FROM shot_mart").fetchone()[0]
    if int(mart_count) != len(shots):
        raise RuntimeError("shot xG rows do not match the shot mart")

    distance_model = BinaryLogit(continuous_idx=(0,))
    distance_model.fit(features[:, [0]], outcomes)
    constant_rate = float(outcomes.mean())

    def pack(split_rows: list[dict]) -> dict:
        y = _outcomes(split_rows)
        full = model.predict_proba(split_rows)
        distance = distance_model.predict_proba(np.array([[float(row["distance"])] for row in split_rows]))
        constant = np.full(len(split_rows), constant_rate)
        if np.any(constant <= 0) or np.any(constant >= 1):
            raise RuntimeError("constant conversion rate is outside (0, 1)")
        return {
            "model": binary_metrics(y, full),
            "distance": binary_metrics(y, distance),
            "constant": binary_metrics(y, constant),
            "_y": y,
            "_full": full,
            "_distance": distance,
            "_constant": constant,
        }

    train_pack = pack(train_rows)
    test_pack = pack(test_rows)
    mask = np.array(
        [
            row["statsbomb_xg"] is not None and np.isfinite(float(row["statsbomb_xg"]))
            for row in test_rows
        ]
    )
    statsbomb_metrics = {"log_loss": None, "brier": None, "n": 0, "goals": 0}
    model_on_statsbomb = {"log_loss": None, "brier": None, "n": 0, "goals": 0}
    statsbomb_bins: list[dict] = []
    if int(mask.sum()) > 0:
        sb = np.clip(np.array([float(row["statsbomb_xg"]) for row in test_rows], dtype=float)[mask], 1e-6, 1 - 1e-6)
        y_sb = test_pack["_y"][mask]
        statsbomb_metrics = binary_metrics(y_sb, sb)
        model_on_statsbomb = binary_metrics(y_sb, test_pack["_full"][mask])
        statsbomb_bins = calibration_bins(y_sb, sb)

    coefficients, intercept = logit.original_coefficients()
    feature_rows = []
    for name, coefficient in zip(FEATURE_NAMES, coefficients, strict=True):
        feature_rows.append(
            {
                "name": name,
                "label": FEATURE_LABELS[name],
                "coefficient": float(coefficient),
                "odds_ratio": float(np.exp(coefficient)),
                "dropped": name in dropped,
            }
        )

    log.info(
        "shot model train n=%s test n=%s penalty rate=%.3f (%s/%s) regularization=%s",
        len(train_rows),
        len(test_rows),
        penalty_rate,
        penalty_goals,
        len(penalties),
        logit.regularization,
    )
    log.info(
        "test shot log loss model=%.4f distance=%.4f constant=%.4f",
        test_pack["model"]["log_loss"],
        test_pack["distance"]["log_loss"],
        test_pack["constant"]["log_loss"],
    )
    visuals = build_visuals(model)
    return {
        "regularization": logit.regularization,
        "dropped_features": dropped,
        "features": feature_rows,
        "intercept": float(intercept),
        "penalty_goals": penalty_goals,
        "penalty_n": len(penalties),
        "penalty_rate": float(penalty_rate),
        "other_goals": other_goals,
        "other_n": len(other),
        "other_rate": float(other_rate),
        "constant_rate": constant_rate,
        "metrics": {
            "train": {key: train_pack[key] for key in ("model", "distance", "constant")},
            "test": {key: test_pack[key] for key in ("model", "distance", "constant")},
            "statsbomb_xg": statsbomb_metrics,
            "model_on_statsbomb_rows": model_on_statsbomb,
        },
        "calibration": {
            "model": calibration_bins(test_pack["_y"], test_pack["_full"]),
            "distance": calibration_bins(test_pack["_y"], test_pack["_distance"]),
            "constant": calibration_bins(test_pack["_y"], test_pack["_constant"]),
            "statsbomb_xg": statsbomb_bins,
        },
        **visuals,
    }


def score_matches(con) -> dict:
    matches = rows_as_dicts(
        con,
        """
        SELECT *
        FROM match_level
        ORDER BY competition_id, match_date, match_id
        """,
    )
    train = [match for match in matches if match["split"] == "train"]
    test = [match for match in matches if match["split"] == "test"]
    if len(train) < 100 or len(test) < 20:
        raise RuntimeError(f"not enough matches to compare results (train={len(train)} test={len(test)})")

    xg_model = MatchLogit().fit([float(match["xg_diff"]) for match in train], [match["result"] for match in train])
    shot_model = MatchLogit().fit(
        [float(match["shot_diff"]) for match in train],
        [match["result"] for match in train],
    )
    train_results = [match["result"] for match in train]

    def evaluate(rows: list[dict]) -> dict:
        results = [match["result"] for match in rows]
        xg_losses = xg_model.log_losses([float(match["xg_diff"]) for match in rows], results)
        shot_losses = shot_model.log_losses([float(match["shot_diff"]) for match in rows], results)
        base_losses, rates = baseline_log_losses(train_results, results)
        return {
            "xg_log_loss": float(xg_losses.mean()),
            "shot_log_loss": float(shot_losses.mean()),
            "baseline_log_loss": float(base_losses.mean()),
            "se": standard_error(shot_losses - xg_losses),
            "n": len(rows),
            "rates": rates,
            "_xg_losses": xg_losses,
            "_shot_losses": shot_losses,
        }

    train_eval = evaluate(train)
    test_eval = evaluate(test)
    groups: dict[str, list[int]] = {}
    for index, match in enumerate(test):
        label = f"{match['competition_name']} {match['season_name']}"
        groups.setdefault(label, []).append(index)
    by_competition = []
    for label, indexes in groups.items():
        idx = np.array(indexes)
        by_competition.append(
            {
                "competition": label,
                "n": int(len(idx)),
                "xg_log_loss": float(test_eval["_xg_losses"][idx].mean()),
                "shot_log_loss": float(test_eval["_shot_losses"][idx].mean()),
            }
        )

    all_diff = [float(match["xg_diff"]) for match in matches]
    probabilities = xg_model.predict_proba(all_diff)
    class_index = {str(label): position for position, label in enumerate(xg_model.clf.classes_)}
    home = probabilities[:, class_index["home_win"]]
    draw = probabilities[:, class_index["draw"]]
    away = probabilities[:, class_index["away_win"]]
    _write_arrow(
        con,
        "match_xpts",
        pa.table(
            {
                "match_id": pa.array([int(match["match_id"]) for match in matches], type=pa.int64()),
                "home_xpts": pa.array(3 * home + draw, type=pa.float64()),
                "away_xpts": pa.array(3 * away + draw, type=pa.float64()),
            }
        ),
    )
    log.info(
        "match test log loss xG=%.4f shots=%.4f baseline=%.4f SE=%.4f n=%s",
        test_eval["xg_log_loss"],
        test_eval["shot_log_loss"],
        test_eval["baseline_log_loss"],
        test_eval["se"],
        test_eval["n"],
    )
    return {
        "train": {key: train_eval[key] for key in ("xg_log_loss", "shot_log_loss", "baseline_log_loss", "n")},
        "test": {
            key: test_eval[key]
            for key in ("xg_log_loss", "shot_log_loss", "baseline_log_loss", "se", "n")
        },
        "by_competition": by_competition,
        "baseline_rates": test_eval["rates"],
        "competitions": list(groups),
    }

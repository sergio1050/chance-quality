"""Logistic shot model and the match-result comparison."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss

from pipeline.config import FEATURE_NAMES, MODEL_SHOT_TYPES, RESULT_CLASSES
from pipeline.geometry import shot_angle, shot_distance


def make_logit(C: float = math.inf) -> LogisticRegression:
    # C=inf is the unpenalized logistic regression. A finite C is the fallback
    # when the unpenalized fit does not converge.
    return LogisticRegression(solver="lbfgs", max_iter=2000, C=C)


def in_design_matrix(row: dict) -> bool:
    """Penalties never enter the design matrix. Nor do other non-open-play shots."""
    if row.get("is_penalty") or row.get("shot_type") == "Penalty":
        return False
    if row.get("shot_type") not in MODEL_SHOT_TYPES:
        return False
    if row.get("distance") is None or row.get("angle") is None:
        return False
    distance = float(row["distance"])
    angle = float(row["angle"])
    return math.isfinite(distance) and math.isfinite(angle)


def row_features(row: dict) -> list[float]:
    body = row["body_part_group"]
    technique = row["technique_group"]
    return [
        float(row["distance"]),
        float(row["angle"]),
        1.0 if body == "head" else 0.0,
        1.0 if body == "other" else 0.0,
        1.0 if row["first_time"] else 0.0,
        1.0 if row["under_pressure"] else 0.0,
        1.0 if technique == "volley" else 0.0,
        1.0 if technique == "other" else 0.0,
    ]


def design_matrix(rows: list[dict]) -> tuple[np.ndarray, np.ndarray, list[str]]:
    kept = [row for row in rows if in_design_matrix(row)]
    if not kept:
        raise ValueError("no shots eligible for the design matrix")
    features = np.array([row_features(row) for row in kept], dtype=float)
    outcomes = np.array([1 if row["is_goal"] else 0 for row in kept], dtype=int)
    return features, outcomes, list(FEATURE_NAMES)


class BinaryLogit:
    """Unpenalized logistic regression with continuous columns scaled for the fit.

    Coefficients are reported on the original scale. Columns with no variance
    are dropped so a constant dummy does not make the Hessian singular.
    """

    def __init__(self, continuous_idx: tuple[int, ...] = (0, 1)):
        self.continuous_idx = continuous_idx
        self.active: np.ndarray | None = None
        self.mean: np.ndarray | None = None
        self.scale: np.ndarray | None = None
        self.clf: LogisticRegression | None = None
        self.regularization = "none"

    def fit(self, features: np.ndarray, outcomes: np.ndarray) -> BinaryLogit:
        if len(np.unique(outcomes)) < 2:
            raise ValueError("shot outcomes have only one class")
        self.active = features.std(axis=0) > 1e-8
        if not np.any(self.active):
            raise ValueError("no varying features")
        self.mean = np.zeros(features.shape[1])
        self.scale = np.ones(features.shape[1])
        for index in self.continuous_idx:
            if not self.active[index]:
                continue
            self.mean[index] = features[:, index].mean()
            deviation = features[:, index].std()
            self.scale[index] = deviation if deviation >= 1e-8 else 1.0
        scaled = self._scale(features)
        self.clf = self._fit_classifier(scaled, outcomes)
        return self

    def _fit_classifier(self, scaled: np.ndarray, outcomes: np.ndarray) -> LogisticRegression:
        classifier = make_logit()
        classifier.fit(scaled, outcomes)
        iterations = int(np.max(classifier.n_iter_))
        if iterations >= classifier.max_iter:
            classifier = make_logit(C=1e6)
            classifier.fit(scaled, outcomes)
            self.regularization = "l2"
        return classifier

    def _scale(self, features: np.ndarray) -> np.ndarray:
        if self.mean is None or self.scale is None or self.active is None:
            raise RuntimeError("model is not fit")
        scaled = (features - self.mean) / self.scale
        return scaled[:, self.active]

    def predict_proba(self, features: np.ndarray) -> np.ndarray:
        if self.clf is None:
            raise RuntimeError("model is not fit")
        probabilities = self.clf.predict_proba(self._scale(features))
        classes = [int(label) for label in self.clf.classes_]
        positive = classes.index(1)
        return probabilities[:, positive]

    def original_coefficients(self) -> tuple[np.ndarray, float]:
        if self.clf is None or self.active is None or self.mean is None or self.scale is None:
            raise RuntimeError("model is not fit")
        scaled_coef = self.clf.coef_.ravel()
        active_idx = np.flatnonzero(self.active)
        coefficients = np.zeros(len(self.active))
        intercept = float(self.clf.intercept_[0])
        for local, global_index in enumerate(active_idx):
            coefficients[global_index] = scaled_coef[local] / self.scale[global_index]
            intercept -= scaled_coef[local] * self.mean[global_index] / self.scale[global_index]
        return coefficients, intercept


@dataclass
class ShotModel:
    logit: BinaryLogit
    penalty_rate: float
    other_rate: float
    penalty_n: int
    penalty_goals: int
    other_n: int
    other_goals: int

    def predict_proba(self, rows: list[dict]) -> np.ndarray:
        features = np.array([row_features(row) for row in rows], dtype=float)
        probabilities = self.logit.predict_proba(features)
        if np.any(probabilities <= 0) or np.any(probabilities >= 1):
            raise RuntimeError("shot probabilities left the open interval (0, 1)")
        return probabilities


def assign_xg(rows: list[dict], model: ShotModel) -> tuple[list[float], list[str]]:
    values = [0.0] * len(rows)
    sources = [""] * len(rows)
    model_rows: list[int] = []
    for index, row in enumerate(rows):
        if row.get("is_penalty") or row.get("shot_type") == "Penalty":
            values[index] = float(model.penalty_rate)
            sources[index] = "penalty_rate"
        elif in_design_matrix(row):
            model_rows.append(index)
            sources[index] = "model"
        else:
            values[index] = float(model.other_rate)
            sources[index] = "other_rate"
    if model_rows:
        predictions = model.predict_proba([rows[index] for index in model_rows])
        for index, probability in zip(model_rows, predictions, strict=True):
            values[index] = float(probability)
    return values, sources


def binary_metrics(outcomes: np.ndarray, probabilities: np.ndarray) -> dict:
    outcomes = np.asarray(outcomes, dtype=int)
    probabilities = np.asarray(probabilities, dtype=float)
    if len(outcomes) == 0:
        raise ValueError("no shots to score")
    if np.any(probabilities <= 0) or np.any(probabilities >= 1):
        raise RuntimeError("probabilities left the open interval (0, 1)")
    return {
        "log_loss": float(log_loss(outcomes, probabilities, labels=[0, 1])),
        "brier": float(brier_score_loss(outcomes, probabilities)),
        "n": int(len(outcomes)),
        "goals": int(outcomes.sum()),
    }


def calibration_bins(outcomes: np.ndarray, probabilities: np.ndarray, n_bins: int = 10) -> list[dict]:
    outcomes = np.asarray(outcomes, dtype=float)
    probabilities = np.asarray(probabilities, dtype=float)
    if len(outcomes) == 0:
        return []
    if float(probabilities.max() - probabilities.min()) < 1e-12:
        return [
            {
                "mean_predicted": float(probabilities.mean()),
                "fraction_positive": float(outcomes.mean()),
                "n": int(len(outcomes)),
            }
        ]
    order = np.argsort(probabilities, kind="mergesort")
    outcomes = outcomes[order]
    probabilities = probabilities[order]
    bins = []
    for indexes in np.array_split(np.arange(len(probabilities)), n_bins):
        if len(indexes) == 0:
            continue
        bins.append(
            {
                "mean_predicted": float(probabilities[indexes].mean()),
                "fraction_positive": float(outcomes[indexes].mean()),
                "n": int(len(indexes)),
            }
        )
    return bins


def _rate(rows: list[dict]) -> tuple[int, int, float]:
    goals = sum(1 for row in rows if row["is_goal"])
    count = len(rows)
    rate = goals / count if count else 0.0
    return goals, count, rate


def profile_row(x: float, y: float, **overrides) -> dict:
    row = {
        "shot_type": "Open Play",
        "is_penalty": False,
        "is_goal": 0,
        "distance": shot_distance(x, y),
        "angle": shot_angle(x, y),
        "body_part_group": "foot",
        "technique_group": "normal",
        "first_time": False,
        "under_pressure": False,
        "x": x,
        "y": y,
    }
    row.update(overrides)
    return row


def _scenario(model: ShotModel, scenario_id: str, label: str, x: float, y: float, **overrides) -> dict:
    row = profile_row(x, y, **overrides)
    probability = float(model.predict_proba([row])[0])
    return {
        "id": scenario_id,
        "label": label,
        "xg": probability,
        "distance": row["distance"],
        "angle_deg": math.degrees(row["angle"]),
    }


def build_visuals(model: ShotModel) -> dict:
    cell = 2
    columns = 120 // cell
    rows = 80 // cell
    grid_rows = []
    for y_index in range(rows):
        batch = []
        for x_index in range(columns):
            batch.append(profile_row(x_index * cell + cell / 2, y_index * cell + cell / 2))
        grid_rows.append(model.predict_proba(batch))
    values = [[float(probability) for probability in row] for row in grid_rows]

    straight = []
    for yards in range(2, 36):
        foot = profile_row(120 - yards, 40)
        head = profile_row(120 - yards, 40, body_part_group="head")
        foot_p, head_p = model.predict_proba([foot, head])
        straight.append(
            {
                "distance": foot["distance"],
                "angle_deg": math.degrees(foot["angle"]),
                "foot": float(foot_p),
                "head": float(head_p),
            }
        )

    fixed = []
    for offset in range(-16, 17):
        dx = math.sqrt(18**2 - offset**2)
        foot = profile_row(120 - dx, 40 + offset)
        head = profile_row(120 - dx, 40 + offset, body_part_group="head")
        foot_p, head_p = model.predict_proba([foot, head])
        fixed.append(
            {
                "distance": foot["distance"],
                "angle_deg": math.degrees(foot["angle"]),
                "y": foot["y"],
                "foot": float(foot_p),
                "head": float(head_p),
            }
        )

    wide_dx = math.sqrt(18**2 - 14**2)
    scenarios = [
        _scenario(model, "spot_foot", "Penalty spot, foot", 108, 40),
        _scenario(model, "spot_head", "Penalty spot, header", 108, 40, body_part_group="head"),
        _scenario(model, "spot_pressure", "Penalty spot, foot, under pressure", 108, 40, under_pressure=True),
        _scenario(model, "spot_first", "Penalty spot, foot, first time", 108, 40, first_time=True),
        _scenario(model, "spot_volley", "Penalty spot, volley", 108, 40, technique_group="volley"),
        _scenario(model, "central_18_foot", "18 yards out, central, foot", 102, 40),
        _scenario(model, "central_18_head", "18 yards out, central, header", 102, 40, body_part_group="head"),
        _scenario(model, "central_24_foot", "24 yards out, central, foot", 96, 40),
        _scenario(model, "wide_18_foot", "18 yards from the goal centre, toward the touchline, foot", 120 - wide_dx, 54),
    ]
    return {
        "heatmap": {
            "x0": 0,
            "y0": 0,
            "cell": cell,
            "ncols": columns,
            "nrows": rows,
            "values": values,
            "description": (
                "Foot, normal technique, not a first-time shot, not under pressure. "
                "Attack is toward the right-hand goal."
            ),
        },
        "curves": {"straight": straight, "fixed_distance": fixed},
        "scenarios": scenarios,
    }


class MatchLogit:
    def __init__(self):
        self.clf: LogisticRegression | None = None

    def fit(self, diff, results) -> MatchLogit:
        features = np.asarray(diff, dtype=float).reshape(-1, 1)
        outcomes = np.asarray(list(results))
        self.clf = make_logit()
        self.clf.fit(features, outcomes)
        missing = set(RESULT_CLASSES) - {str(label) for label in self.clf.classes_}
        if missing:
            raise RuntimeError(f"match model is missing classes {sorted(missing)}")
        return self

    def predict_proba(self, diff) -> np.ndarray:
        if self.clf is None:
            raise RuntimeError("match model is not fit")
        features = np.asarray(diff, dtype=float).reshape(-1, 1)
        return self.clf.predict_proba(features)

    def log_losses(self, diff, results) -> np.ndarray:
        probabilities = self.predict_proba(diff)
        index = {str(label): position for position, label in enumerate(self.clf.classes_)}
        chosen = np.array([index[str(label)] for label in results])
        taken = probabilities[np.arange(len(chosen)), chosen]
        if np.any(taken <= 0) or np.any(taken >= 1):
            raise RuntimeError("match probabilities left the open interval (0, 1)")
        return -np.log(taken)


def baseline_log_losses(train_results, eval_results) -> tuple[np.ndarray, dict[str, float]]:
    train = np.asarray(list(train_results))
    rates = {label: float(np.mean(train == label)) for label in RESULT_CLASSES}
    if any(rate <= 0 for rate in rates.values()):
        raise RuntimeError(f"training results are missing a class: {rates}")
    losses = np.array([-math.log(rates[str(label)]) for label in eval_results], dtype=float)
    return losses, rates


def standard_error(values: np.ndarray) -> float:
    if len(values) < 2:
        return 0.0
    return float(np.asarray(values, dtype=float).std(ddof=1) / math.sqrt(len(values)))

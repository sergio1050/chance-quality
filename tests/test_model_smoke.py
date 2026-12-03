import numpy as np

from pipeline.config import FEATURE_NAMES
from pipeline.model import BinaryLogit, ShotModel, assign_xg, design_matrix, in_design_matrix


def _shot(index: int, **overrides) -> dict:
    row = {
        "shot_type": "Open Play",
        "is_penalty": False,
        "is_goal": 1 if index in {0, 1, 3, 4, 7, 12} else 0,
        "distance": 6 + index,
        "angle": 0.35 + (index % 5) * 0.04,
        "body_part_group": "foot",
        "technique_group": "normal",
        "first_time": index % 2 == 0,
        "under_pressure": index % 3 == 0,
    }
    row.update(overrides)
    return row


def test_penalties_are_not_in_the_design_matrix():
    rows = [_shot(index) for index in range(6)]
    rows.append(_shot(6, shot_type="Free Kick"))
    rows.append(_shot(7, shot_type="Penalty", is_penalty=True))
    rows.append(_shot(8, shot_type="Corner"))
    rows.append(_shot(9, shot_type="Open Play", is_penalty=True))
    features, _outcomes, names = design_matrix(rows)
    assert features.shape == (7, len(FEATURE_NAMES))
    assert names == list(FEATURE_NAMES)
    joined = " ".join(names).lower()
    assert "penalty" not in joined
    assert "statsbomb" not in joined
    assert in_design_matrix(rows[6])
    assert not in_design_matrix(rows[7])
    assert not in_design_matrix(rows[8])
    assert not in_design_matrix(rows[9])


def test_probabilities_stay_inside_the_open_interval():
    rows = [_shot(index) for index in range(24)]
    features, outcomes, _names = design_matrix(rows)
    model = BinaryLogit(continuous_idx=(0, 1))
    model.fit(features, outcomes)
    probabilities = model.predict_proba(features)
    assert probabilities.shape == (24,)
    assert np.all(probabilities > 0)
    assert np.all(probabilities < 1)


def test_assign_xg_uses_the_penalty_rate():
    class Stub:
        penalty_rate = 0.8
        other_rate = 0.05

        def predict_proba(self, rows):
            return np.array([0.11 for _row in rows])

    rows = [
        _shot(0, shot_type="Open Play"),
        _shot(1, shot_type="Penalty", is_penalty=True),
        _shot(2, shot_type="Corner"),
    ]
    values, sources = assign_xg(rows, Stub())
    assert values[0] == 0.11
    assert sources[0] == "model"
    assert values[1] == 0.8
    assert sources[1] == "penalty_rate"
    assert values[2] == 0.05
    assert sources[2] == "other_rate"
    assert isinstance(Stub(), ShotModel) or values[1] == Stub.penalty_rate

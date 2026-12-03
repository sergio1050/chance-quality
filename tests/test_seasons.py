import pytest

from pipeline.config import ALLOWLIST
from pipeline.seasons import assert_catalog_name, decide_season


def _spec(name: str):
    return next(spec for spec in ALLOWLIST if spec.name_contains == name)


def test_full_season_gate():
    premier = decide_season(_spec("Premier League"), 380, 20)
    assert premier["keep"] and premier["split"] == "train"
    assert "training" in premier["reason"]

    ligue = decide_season(_spec("Ligue 1"), 377, 20)
    assert not ligue["keep"] and ligue["split"] == "dropped"
    assert "377" in ligue["reason"] and "380" in ligue["reason"]

    bundesliga = decide_season(_spec("Bundesliga"), 34, 18)
    assert not bundesliga["keep"]
    assert "306" in bundesliga["reason"]

    world_cup = decide_season(_spec("World Cup"), 64, 32)
    assert world_cup["keep"] and world_cup["split"] == "test"

    euro = decide_season(_spec("Euro"), 50, 24)
    assert not euro["keep"]

    league = decide_season(_spec("Indian Super"), 115, 11)
    assert league["keep"] and league["split"] == "optional"
    assert "match table only" in league["reason"]

    thin = decide_season(_spec("Indian Super"), 20, 2)
    assert not thin["keep"]


def test_catalog_name_must_match_the_id():
    spec = _spec("Premier League")
    assert_catalog_name(spec, "Premier League")
    with pytest.raises(ValueError):
        assert_catalog_name(spec, "La Liga")

from pipeline.narrative import (
    build_league_view,
    finding_sentence,
    ordinal,
    select_stories,
    shot_readings,
)


def test_ordinals():
    assert [ordinal(n) for n in (1, 2, 3, 4, 11, 12, 13, 21)] == [
        "1st",
        "2nd",
        "3rd",
        "4th",
        "11th",
        "12th",
        "13th",
        "21st",
    ]


def test_clear_xg_gap_is_named():
    finding = finding_sentence(
        xg_log_loss=0.90,
        shot_log_loss=1.02,
        baseline_log_loss=1.10,
        se=0.01,
        n=115,
        competitions=["FIFA World Cup 2022", "UEFA Euro 2024"],
        by_competition=[
            {"competition": "FIFA World Cup 2022", "n": 64, "xg_log_loss": 0.91, "shot_log_loss": 1.01},
            {"competition": "UEFA Euro 2024", "n": 51, "xg_log_loss": 0.89, "shot_log_loss": 1.03},
        ],
    )
    assert finding["better"] == "xg"
    assert finding["gap"] == 0.12
    assert "predicted the result better" in finding["sentence"]
    assert "0.900" in finding["sentence"]
    assert "1.020" in finding["sentence"]
    assert "+0.120" in finding["sentence"]
    assert "do not all agree" not in finding["sentence"]
    assert finding["beats_baseline"] is True
    assert finding["baseline_note"] is None


def test_small_gap_is_not_called_a_win():
    finding = finding_sentence(
        xg_log_loss=1.0,
        shot_log_loss=1.004,
        baseline_log_loss=1.05,
        se=0.01,
        n=100,
        competitions=["FIFA World Cup 2022", "UEFA Euro 2024"],
        by_competition=[],
    )
    assert finding["better"] == "unclear"
    assert "not clearly separated" in finding["sentence"]
    assert "predicted the result better" not in finding["sentence"]


def test_shot_volume_can_win():
    finding = finding_sentence(
        xg_log_loss=1.05,
        shot_log_loss=0.90,
        baseline_log_loss=1.10,
        se=0.01,
        n=80,
        competitions=["FIFA World Cup 2022"],
        by_competition=[],
    )
    assert finding["better"] == "shots"
    assert "shot difference predicted the result better" in finding["sentence"]


def test_tied_gap_and_opposite_competitions():
    tied = finding_sentence(
        xg_log_loss=1,
        shot_log_loss=1,
        baseline_log_loss=1,
        se=0.01,
        n=10,
        competitions=["A"],
        by_competition=[],
    )
    assert tied["better"] == "tie"
    assert tied["baseline_note"] is not None

    split = finding_sentence(
        xg_log_loss=0.95,
        shot_log_loss=1.05,
        baseline_log_loss=1.2,
        se=0.01,
        n=100,
        competitions=["FIFA World Cup 2022", "UEFA Euro 2024"],
        by_competition=[
            {"competition": "FIFA World Cup 2022", "n": 64, "xg_log_loss": 0.90, "shot_log_loss": 1.10},
            {"competition": "UEFA Euro 2024", "n": 51, "xg_log_loss": 1.10, "shot_log_loss": 0.90},
        ],
    )
    assert "do not all agree" in split["sentence"]


def _team(**kwargs):
    row = {
        "team": "Club",
        "played": 38,
        "points": 60,
        "goal_diff": 10,
        "goals_for": 50,
        "goals_against": 40,
        "xg_for": 50,
        "xg_against": 45,
        "shots_for": 400,
        "shots_against": 400,
        "xpts": 60,
    }
    row.update(kwargs)
    return row


def test_leicester_callout_uses_the_measured_ranks():
    view = build_league_view(
        "Premier League",
        "2015/2016",
        2,
        [
            _team(team="Leicester City", points=81, goal_diff=30, goals_for=68, xg_for=50, xg_against=45, xpts=60.3),
            _team(team="Arsenal", points=71, goal_diff=25, goals_for=65, xg_for=70, xg_against=50, xpts=75),
        ],
        "Leicester City",
    )
    assert view["teams"][0]["team"] == "Leicester City"
    assert view["teams"][0]["highlight"] is True
    assert view["highlight_team"] == "Leicester City"
    assert "Leicester City finished 1st with 81 points" in view["callout"]
    assert "+5.0" in view["callout"]
    assert "2nd on xG difference" in view["callout"]
    assert "60.3" in view["callout"]


def _match(**overrides):
    row = {
        "match_id": 1,
        "split": "test",
        "result": "home_win",
        "home_team_name": "Home",
        "away_team_name": "Away",
        "home_score": 1,
        "away_score": 0,
        "home_xg": 1.0,
        "away_xg": 1.0,
        "home_shots": 10,
        "away_shots": 10,
        "competition_name": "FIFA World Cup",
        "season_name": "2022",
        "match_date": "2022-11-20",
        "competition_stage": "Group Stage",
    }
    row.update(overrides)
    row["shot_diff"] = row["home_shots"] - row["away_shots"]
    row["xg_diff"] = row["home_xg"] - row["away_xg"]
    return row


def test_stories_prefer_an_upset_and_a_draw_from_the_test_set():
    matches = [
        _match(
            match_id=1,
            home_score=2,
            away_score=0,
            home_xg=2.5,
            away_xg=0.4,
            home_shots=15,
            away_shots=5,
        ),
        _match(
            match_id=2,
            home_team_name="A",
            away_team_name="B",
            home_score=1,
            away_score=0,
            home_xg=0.4,
            away_xg=1.8,
            home_shots=6,
            away_shots=14,
        ),
        _match(
            match_id=3,
            result="draw",
            home_score=1,
            away_score=1,
            home_xg=2.2,
            away_xg=0.5,
            home_shots=12,
            away_shots=8,
        ),
        _match(
            match_id=4,
            split="train",
            result="away_win",
            home_score=0,
            away_score=1,
            home_xg=2.0,
            away_xg=0.2,
            home_shots=16,
            away_shots=4,
        ),
        _match(
            match_id=5,
            home_score=2,
            away_score=1,
            home_xg=1.6,
            away_xg=0.7,
            home_shots=7,
            away_shots=16,
        ),
    ]
    picked = select_stories(matches)
    assert [story["match_id"] for story in picked] == [2, 3, 5]
    assert picked[0]["kicker"] == "Won with the lower xG"
    assert "A 1–0 B" in picked[0]["note"]
    assert "won while trailing by 1.40 xG" in picked[0]["note"]
    assert picked[1]["kicker"] == "Level score, uneven xG"
    assert picked[2]["kicker"] == "Shots and xG disagreed"


def test_shot_readings_follow_the_probabilities():
    def scenario(scenario_id, xg, distance, angle):
        return {"id": scenario_id, "xg": xg, "distance": distance, "angle_deg": angle}

    sentences = shot_readings(
        [
            scenario("spot_foot", 0.30, 12, 36.9),
            scenario("spot_head", 0.10, 12, 36.9),
            scenario("central_24_foot", 0.08, 24, 18.4),
            scenario("central_18_foot", 0.16, 18, 25.1),
            scenario("wide_18_foot", 0.07, 18, 12.0),
            scenario("spot_pressure", 0.22, 12, 36.9),
            scenario("spot_first", 0.34, 12, 36.9),
        ]
    )
    assert "30.0%" in sentences[0]
    assert "10.0%" in sentences[0]
    assert "lower than the foot shot" in sentences[0]
    assert "lower than the closer shot" in sentences[1]
    assert "lower than the central shot" in sentences[2]

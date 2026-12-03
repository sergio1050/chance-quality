"""Sentences and labels built only from measured numbers."""

from __future__ import annotations

from pipeline.config import SHORT_NAMES


def r1(value: float) -> float:
    return float(f"{float(value):.1f}")


def r2(value: float) -> float:
    return float(f"{float(value):.2f}")


def r3(value: float) -> float:
    return float(f"{float(value):.3f}")


def r4(value: float) -> float:
    return float(f"{float(value):.4f}")


def ordinal(n: int) -> str:
    if 10 <= (n % 100) <= 20:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def _and_list(items: list[str]) -> str:
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return f"{items[0]} and {items[1]}"
    return ", ".join(items[:-1]) + f", and {items[-1]}"


def short_team(name: str) -> str:
    return SHORT_NAMES.get(name, name)


def finding_sentence(
    *,
    xg_log_loss: float,
    shot_log_loss: float,
    baseline_log_loss: float,
    se: float,
    n: int,
    competitions: list[str],
    by_competition: list[dict],
) -> dict:
    xg_display = r3(xg_log_loss)
    shot_display = r3(shot_log_loss)
    gap = r3(shot_display - xg_display)
    se_display = r3(se)
    base_display = r3(baseline_log_loss)
    clear = abs(gap) > (1.96 * se_display if se_display else 0)
    if gap == 0:
        better = "tie"
        verdict = "xG difference and shot difference landed on the same log loss"
    elif not clear:
        better = "unclear"
        verdict = "xG difference and shot difference were not clearly separated"
    elif gap > 0:
        better = "xg"
        verdict = "xG difference predicted the result better than shot difference"
    else:
        better = "shots"
        verdict = "shot difference predicted the result better than xG difference"

    rounded_comps = []
    signs = []
    for row in by_competition:
        comp_xg = r3(row["xg_log_loss"])
        comp_shots = r3(row["shot_log_loss"])
        comp_gap = r3(comp_shots - comp_xg)
        rounded_comps.append(
            {
                "competition": row["competition"],
                "n": int(row["n"]),
                "xg_log_loss": comp_xg,
                "shot_log_loss": comp_shots,
                "gap": comp_gap,
            }
        )
        if comp_gap > 0:
            signs.append(1)
        elif comp_gap < 0:
            signs.append(-1)

    sentence = (
        f"On {n} held-out matches ({_and_list(competitions)}), {verdict}: "
        f"log loss {xg_display:.3f} for xG difference and {shot_display:.3f} for shot difference "
        f"(gap {gap:+.3f}, SE {se_display:.3f})."
    )
    if len(rounded_comps) >= 2 and 1 in signs and -1 in signs:
        sentence += " The competitions do not all agree; the pooled number is the headline."

    beats_baseline = min(xg_display, shot_display) < base_display
    baseline_note = None
    if not beats_baseline:
        baseline_note = (
            "Neither difference beat a constant prediction of the training result rates "
            f"(log loss {base_display:.3f})."
        )
    return {
        "sentence": sentence,
        "xg_log_loss": xg_display,
        "shot_log_loss": shot_display,
        "gap": gap,
        "se": se_display,
        "n": int(n),
        "better": better,
        "baseline_log_loss": base_display,
        "beats_baseline": beats_baseline,
        "baseline_note": baseline_note,
        "competitions": list(competitions),
        "by_competition": rounded_comps,
    }


def _rank_phrase(team: dict, teams: list[dict], rank_key: str) -> str:
    label = ordinal(int(team[rank_key]))
    tied = sum(1 for other in teams if other[rank_key] == team[rank_key]) > 1
    return f"joint {label}" if tied else label


def _place_phrase(team: dict, teams: list[dict]) -> str:
    phrase = _rank_phrase(team, teams, "rank_points")
    level_on_points = any(
        other["points"] == team["points"] and other["team"] != team["team"] for other in teams
    )
    if level_on_points and not phrase.startswith("joint"):
        return f"{phrase} on goal difference"
    return phrase


def league_callout(teams: list[dict], highlight: dict | None) -> str:
    subject = highlight if highlight is not None else teams[0]
    place = _place_phrase(subject, teams)
    if highlight is None:
        return (
            f"{subject['team']} finished {place} with {subject['points']} points "
            f"and an xG difference of {subject['xg_diff']:+.1f}."
        )
    xg_place = _rank_phrase(subject, teams, "rank_xg")
    return (
        f"{subject['team']} finished {place} with {subject['points']} points "
        f"and an xG difference of {subject['xg_diff']:+.1f} ({xg_place} on xG difference). "
        f"The xG-difference model assigned {subject['xpts']:.1f} expected points."
    )


def build_league_view(
    competition: str,
    season: str,
    competition_id: int,
    teams: list[dict],
    highlight_name: str | None,
) -> dict:
    cleaned = []
    for team in teams:
        xg_for = r1(team["xg_for"])
        xg_against = r1(team["xg_against"])
        cleaned.append(
            {
                "team": team["team"],
                "short": short_team(team["team"]),
                "played": int(team["played"]),
                "points": int(team["points"]),
                "goal_diff": int(team["goal_diff"]),
                "goals_for": int(team["goals_for"]),
                "goals_against": int(team["goals_against"]),
                "xg_for": xg_for,
                "xg_against": xg_against,
                "xg_diff": r1(xg_for - xg_against),
                "shots_for": int(team["shots_for"]),
                "shots_against": int(team["shots_against"]),
                "xpts": r1(team["xpts"]),
            }
        )
    by_points = sorted(
        cleaned,
        key=lambda team: (-team["points"], -team["goal_diff"], -team["goals_for"], team["team"]),
    )

    def assign(rows: list[dict], rank_key: str, score) -> None:
        for team in rows:
            team[rank_key] = 1 + sum(1 for other in rows if score(other) > score(team))

    assign(by_points, "rank_points", lambda team: (team["points"], team["goal_diff"], team["goals_for"]))
    assign(by_points, "rank_xg", lambda team: (team["xg_diff"],))
    highlight = None
    if highlight_name:
        highlight = next(
            (team for team in by_points if highlight_name.casefold() in team["team"].casefold()),
            None,
        )
    for team in by_points:
        team["highlight"] = highlight is not None and team["team"] == highlight["team"]
    slug = {
        2: "premier-league",
        12: "serie-a",
    }.get(competition_id, str(competition_id))
    return {
        "key": slug,
        "competition": competition,
        "season": season,
        "competition_id": competition_id,
        "in_sample": True,
        "highlight_team": None if highlight is None else highlight["team"],
        "callout": league_callout(by_points, highlight),
        "teams": by_points,
    }


def _sign(value: float) -> int:
    value = float(value)
    if value > 1e-9:
        return 1
    if value < -1e-9:
        return -1
    return 0


def upset_margin(match: dict) -> float:
    if match["result"] == "draw":
        return 0.0
    if match["result"] == "home_win":
        return float(match["away_xg"]) - float(match["home_xg"])
    if match["result"] == "away_win":
        return float(match["home_xg"]) - float(match["away_xg"])
    return 0.0


def _with_rounded_xg(match: dict) -> dict:
    item = dict(match)
    item["home_xg"] = r2(match["home_xg"])
    item["away_xg"] = r2(match["away_xg"])
    item["xg_diff"] = r2(item["home_xg"] - item["away_xg"])
    item["home_shots"] = int(match["home_shots"])
    item["away_shots"] = int(match["away_shots"])
    item["shot_diff"] = item["home_shots"] - item["away_shots"]
    item["home_score"] = int(match["home_score"])
    item["away_score"] = int(match["away_score"])
    return item


def story_kicker(match: dict) -> str:
    if match["result"] == "draw" and abs(float(match["xg_diff"])) >= 0.25:
        return "Level score, uneven xG"
    if upset_margin(match) > 0.05:
        return "Won with the lower xG"
    if (
        _sign(match["shot_diff"]) != 0
        and _sign(match["xg_diff"]) != 0
        and _sign(match["shot_diff"]) != _sign(match["xg_diff"])
    ):
        return "Shots and xG disagreed"
    return "Score and chances diverged"


def story_note(match: dict) -> str:
    home = match["home_team_name"]
    away = match["away_team_name"]
    home_xg = float(match["home_xg"])
    away_xg = float(match["away_xg"])
    note = (
        f"{home} {match['home_score']}–{match['away_score']} {away}. "
        f"xG {home_xg:.2f}–{away_xg:.2f}, "
        f"shots {int(match['home_shots'])}–{int(match['away_shots'])}."
    )
    if match["result"] == "draw":
        if abs(home_xg - away_xg) >= 0.05:
            leader = home if home_xg > away_xg else away
            note += f" The match was drawn, with {leader} ahead by {r2(abs(home_xg - away_xg)):.2f} xG."
        return note
    if match["result"] == "home_win":
        winner, winner_xg, loser_xg = home, home_xg, away_xg
    else:
        winner, winner_xg, loser_xg = away, away_xg, home_xg
    if winner_xg + 0.005 < loser_xg:
        note += f" {winner} won while trailing by {r2(loser_xg - winner_xg):.2f} xG."
    shot_gap = int(match["home_shots"]) - int(match["away_shots"])
    xg_gap = home_xg - away_xg
    if _sign(shot_gap) != 0 and _sign(xg_gap) != 0 and _sign(shot_gap) != _sign(xg_gap):
        shot_leader = home if shot_gap > 0 else away
        xg_leader = home if xg_gap > 0 else away
        note += f" {shot_leader} had more shots; {xg_leader} had more xG."
    return note


def select_stories(matches: list[dict], limit: int = 3) -> list[dict]:
    test = [_with_rounded_xg(match) for match in matches if match.get("split") == "test"]
    chosen: list[dict] = []
    seen: set[int] = set()

    def add(match: dict | None) -> None:
        if match is None:
            return
        match_id = int(match["match_id"])
        if match_id in seen:
            return
        seen.add(match_id)
        chosen.append(match)

    upsets = [match for match in test if upset_margin(match) > 0]
    add(max(upsets, key=upset_margin) if upsets else None)

    draws = [match for match in test if match["result"] == "draw"]
    draw_pool = [match for match in draws if abs(float(match["xg_diff"])) >= 0.4] or draws
    add(max(draw_pool, key=lambda match: abs(float(match["xg_diff"]))) if draw_pool else None)

    disagreements = [
        match
        for match in test
        if _sign(match["shot_diff"]) != 0
        and _sign(match["xg_diff"]) != 0
        and _sign(match["shot_diff"]) != _sign(match["xg_diff"])
    ]
    add(max(disagreements, key=lambda match: abs(float(match["xg_diff"]))) if disagreements else None)

    remainder = sorted(
        test,
        key=lambda match: abs(
            (match["home_score"] - match["away_score"]) - (match["home_xg"] - match["away_xg"])
        ),
        reverse=True,
    )
    for match in remainder:
        if len(chosen) >= limit:
            break
        add(match)

    annotated = []
    for match in chosen[:limit]:
        item = dict(match)
        item["kicker"] = story_kicker(match)
        item["note"] = story_note(match)
        annotated.append(item)
    return annotated


def pct(xg: float) -> str:
    return f"{float(xg) * 100:.1f}%"


def compared_with(value: float, baseline: float, noun: str) -> str:
    if abs(float(value) - float(baseline)) < 5e-5:
        return f"the same as the {noun}"
    word = "lower" if float(value) < float(baseline) else "higher"
    return f"{word} than the {noun}"


def shot_readings(scenarios: list[dict]) -> list[str]:
    by_id = {item["id"]: item for item in scenarios}
    foot = by_id["spot_foot"]
    head = by_id["spot_head"]
    far = by_id["central_24_foot"]
    mid = by_id["central_18_foot"]
    wide = by_id["wide_18_foot"]
    pressure = by_id["spot_pressure"]
    first = by_id["spot_first"]
    return [
        (
            f"At the penalty spot, a normal foot shot with no pressure is {pct(foot['xg'])}. "
            f"A header from the same spot, same technique, is {pct(head['xg'])}, "
            f"{compared_with(head['xg'], foot['xg'], 'foot shot')}."
        ),
        (
            f"A central foot shot at {foot['distance']:.0f} yards is {pct(foot['xg'])}; "
            f"at {far['distance']:.0f} yards it is {pct(far['xg'])}, "
            f"{compared_with(far['xg'], foot['xg'], 'closer shot')}. "
            f"The angle at {foot['distance']:.0f} yards is {foot['angle_deg']:.1f}°, "
            f"and at {far['distance']:.0f} yards it is {far['angle_deg']:.1f}°."
        ),
        (
            f"At {mid['distance']:.0f} yards from the goal centre, a central foot shot "
            f"(angle {mid['angle_deg']:.1f}°) is {pct(mid['xg'])}. "
            f"Toward the touchline the angle is {wide['angle_deg']:.1f}° and the model assigns "
            f"{pct(wide['xg'])}, {compared_with(wide['xg'], mid['xg'], 'central shot')}."
        ),
        (
            f"From the penalty spot, under pressure the foot shot is {pct(pressure['xg'])} "
            f"and a first-time foot shot is {pct(first['xg'])}, against {pct(foot['xg'])} "
            "for the baseline foot shot."
        ),
    ]


def reference_sentence(ours: dict, statsbomb: dict) -> str:
    if not statsbomb or int(statsbomb.get("n", 0)) == 0:
        return "StatsBomb xG was not available on the test shots. It is never used as a feature."
    return (
        f"On the {int(statsbomb['n'])} test shots with a StatsBomb xG, this model's log loss is "
        f"{r3(ours['log_loss']):.3f} and its Brier score is {r3(ours['brier']):.3f}. "
        f"StatsBomb's own xG has log loss {r3(statsbomb['log_loss']):.3f} and Brier score "
        f"{r3(statsbomb['brier']):.3f}. StatsBomb xG is a reference only and is not a feature."
    )


def left_out_lines(
    *,
    own_goal_events: int,
    penalty_goals: int,
    penalty_n: int,
    other_goals: int,
    other_n: int,
    outcome_own_goals: int,
) -> list[str]:
    penalty_pct = 100 * penalty_goals / penalty_n
    lines = [
        (
            f"Own goals are not shots. {own_goal_events} own-goal event rows were excluded. "
            "The scoreline still includes them."
        ),
        (
            "Penalties are not in the logistic design matrix. Each penalty is worth the "
            f"training conversion rate, {penalty_goals} of {penalty_n} ({penalty_pct:.1f}%)."
        ),
        "StatsBomb's own xG is never a feature.",
        "Defender location, goalkeeper position, and the freeze frame are not used.",
        "The match model uses one number, home minus away. It does not simulate a scoreline.",
    ]
    if outcome_own_goals:
        lines.append(
            f"{outcome_own_goals} events were coded as shots with an own-goal outcome and were excluded."
        )
    if other_n:
        lines.append(
            "Shots that are not open play, direct free kicks, or penalties "
            f"({other_goals} goals from {other_n} training shots) get that training conversion rate "
            "instead of a logistic prediction."
        )
    else:
        lines.append("Every training shot was open play, a direct free kick, or a penalty.")
    lines.append(
        "Home and away follow the StatsBomb match record. In tournaments that is the designated home side."
    )
    lines.append(
        "The constant match prediction uses the training leagues' home, draw, and away rates, "
        "so it carries club home advantage into the tournaments."
    )
    return lines

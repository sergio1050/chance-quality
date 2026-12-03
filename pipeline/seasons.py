"""Decide which allowlisted seasons are complete enough to use."""

from __future__ import annotations

from pipeline.config import SeasonSpec


def assert_catalog_name(spec: SeasonSpec, competition_name: str) -> None:
    if spec.name_contains.casefold() not in competition_name.casefold():
        raise ValueError(
            f"competition {spec.competition_id}/{spec.season_id} is {competition_name!r}, "
            f"which does not contain {spec.name_contains!r}"
        )


def decide_season(spec: SeasonSpec, match_count: int, team_count: int) -> dict:
    """Keep a training league only when the match count is the full season.

    Held-out tournaments stay in the test only when the file is the full
    tournament. The optional competition is a match-table filter, never
    part of the fit or the headline score.
    """
    if spec.role == "train":
        if spec.expected_matches is None:
            raise ValueError(f"{spec.name_contains} needs an expected match count")
        keep = match_count == spec.expected_matches
        split = "train" if keep else "dropped"
        if keep:
            reason = f"Kept for training: {match_count} matches, a full season."
        else:
            reason = (
                f"Left out of training: {match_count} matches in the file, "
                f"not a full {spec.expected_matches}-match season."
            )
    elif spec.role == "test":
        if spec.expected_matches is None:
            raise ValueError(f"{spec.name_contains} needs an expected match count")
        keep = match_count == spec.expected_matches
        split = "test" if keep else "dropped"
        if keep:
            reason = f"Held out for testing: {match_count} matches, the full tournament."
        else:
            reason = (
                f"Left out of the test: {match_count} matches in the file, "
                f"not the full {spec.expected_matches}-match tournament."
            )
    elif spec.role == "optional":
        keep = match_count >= 90 and team_count >= 8
        split = "optional" if keep else "dropped"
        if keep:
            reason = (
                f"Shown in the match table only: {match_count} matches and {team_count} teams. "
                "Not used to fit the model or score the headline."
            )
        else:
            reason = (
                f"Left out: {match_count} matches and {team_count} teams is too thin to show."
            )
    else:
        raise ValueError(f"unknown season role {spec.role}")

    return {
        "competition_id": spec.competition_id,
        "season_id": spec.season_id,
        "role": spec.role,
        "split": split,
        "match_count": match_count,
        "team_count": team_count,
        "expected_matches": spec.expected_matches,
        "keep": keep,
        "reason": reason,
    }

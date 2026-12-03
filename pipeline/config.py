"""Paths, the question, and the StatsBomb allowlist."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RAW = DATA / "raw"
INTERIM = DATA / "interim"
SQL = ROOT / "sql"
WEB_DATA = ROOT / "web" / "data"

DB_PATH = INTERIM / "analysis.duckdb"
MATCHES_PARQUET = INTERIM / "matches.parquet"
EVENTS_PARQUET = INTERIM / "events.parquet"
INGEST_SIGNATURE = INTERIM / "ingest_signature.json"

BASE_URL = "https://raw.githubusercontent.com/statsbomb/open-data/master/data"
SOURCE_URL = "https://github.com/statsbomb/open-data"
USER_AGENT = "football-xg-analytics/1.0 (+https://github.com/statsbomb/open-data)"

QUESTION = (
    "After you account for where a shot is taken, does chance quality "
    "(expected goals) predict who wins better than counting shots?"
)


@dataclass(frozen=True)
class SeasonSpec:
    competition_id: int
    season_id: int
    role: str
    expected_matches: int | None
    name_contains: str


# Train on a competition only when the file is a full season.
# Test tournaments are held out in full. The Indian Super League is a
# match-table filter when the file is complete enough to show.
ALLOWLIST: tuple[SeasonSpec, ...] = (
    SeasonSpec(2, 27, "train", 380, "Premier League"),
    SeasonSpec(12, 27, "train", 380, "Serie A"),
    SeasonSpec(7, 27, "train", 380, "Ligue 1"),
    SeasonSpec(9, 27, "train", 306, "Bundesliga"),
    SeasonSpec(43, 106, "test", 64, "World Cup"),
    SeasonSpec(55, 282, "test", 51, "Euro"),
    SeasonSpec(1238, 108, "optional", None, "Indian Super"),
)

GOAL_X = 120.0
GOAL_CENTRE_Y = 40.0
POST_Y_LOW = 36.0
POST_Y_HIGH = 44.0
PENALTY_SPOT = (108.0, 40.0)

FEATURE_NAMES: tuple[str, ...] = (
    "distance",
    "angle",
    "body_head",
    "body_other",
    "first_time",
    "under_pressure",
    "tech_volley",
    "tech_other",
)

FEATURE_LABELS: dict[str, str] = {
    "distance": "Distance (yards)",
    "angle": "Angle between the posts (radians)",
    "body_head": "Header (versus foot)",
    "body_other": "Other body part (versus foot)",
    "first_time": "First time",
    "under_pressure": "Under pressure",
    "tech_volley": "Volley or half-volley (versus normal)",
    "tech_other": "Other technique (versus normal)",
}

RESULT_CLASSES: tuple[str, ...] = ("home_win", "draw", "away_win")

MODEL_SHOT_TYPES = frozenset({"Open Play", "Free Kick"})
SHORT_NAMES: dict[str, str] = {
    "AFC Bournemouth": "Bournemouth",
    "Leicester City": "Leicester",
    "Manchester City": "Man City",
    "Manchester United": "Man Utd",
    "Newcastle United": "Newcastle",
    "Norwich City": "Norwich",
    "Stoke City": "Stoke",
    "Swansea City": "Swansea",
    "Tottenham Hotspur": "Tottenham",
    "West Bromwich Albion": "West Brom",
    "West Ham United": "West Ham",
    "AC Milan": "Milan",
    "AS Roma": "Roma",
    "Hellas Verona": "Verona",
    "Inter Milan": "Inter",
}

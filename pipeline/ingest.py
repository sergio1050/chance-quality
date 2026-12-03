"""Flatten StatsBomb JSON into shot and match tables. No modelling here."""

from __future__ import annotations

import json
import logging
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from pipeline.config import EVENTS_PARQUET, INGEST_SIGNATURE, INTERIM, MATCHES_PARQUET
from pipeline.download import event_path, kept_match_records

log = logging.getLogger("pipeline")

KEEP_TYPES = frozenset({"Shot", "Own Goal For", "Own Goal Against"})

MATCH_SCHEMA = pa.schema(
    [
        ("match_id", pa.int64()),
        ("competition_id", pa.int32()),
        ("season_id", pa.int32()),
        ("competition_name", pa.string()),
        ("season_name", pa.string()),
        ("country_name", pa.string()),
        ("match_date", pa.date32()),
        ("competition_stage", pa.string()),
        ("home_team_id", pa.int64()),
        ("home_team_name", pa.string()),
        ("away_team_id", pa.int64()),
        ("away_team_name", pa.string()),
        ("home_score", pa.int32()),
        ("away_score", pa.int32()),
        ("match_status", pa.string()),
        ("split", pa.string()),
    ]
)

EVENT_SCHEMA = pa.schema(
    [
        ("match_id", pa.int64()),
        ("event_id", pa.string()),
        ("event_index", pa.int32()),
        ("type_name", pa.string()),
        ("period", pa.int32()),
        ("minute", pa.int32()),
        ("team_id", pa.int64()),
        ("team_name", pa.string()),
        ("player_name", pa.string()),
        ("x", pa.float64()),
        ("y", pa.float64()),
        ("shot_type", pa.string()),
        ("shot_outcome", pa.string()),
        ("body_part", pa.string()),
        ("technique", pa.string()),
        ("first_time", pa.bool_()),
        ("under_pressure", pa.bool_()),
        ("statsbomb_xg", pa.float64()),
        ("play_pattern", pa.string()),
    ]
)


def _nested_name(container: dict | None, key: str) -> str | None:
    if not isinstance(container, dict):
        return None
    value = container.get(key)
    if isinstance(value, dict):
        name = value.get("name")
        return name if isinstance(name, str) else None
    return None


def _as_int(value) -> int | None:
    if value is None:
        return None
    return int(value)


def _as_float(value) -> float | None:
    if value is None:
        return None
    return float(value)


def extract_event_file(path_str: str) -> list[dict]:
    """Keep shots and own-goal events. SQL decides which of those are shots."""
    path = Path(path_str)
    match_id = int(path.stem)
    try:
        events = json.loads(path.read_text())
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"corrupt event file {path.name}") from exc
    rows: list[dict] = []
    for event in events:
        type_name = _nested_name(event, "type")
        if type_name not in KEEP_TYPES:
            continue
        team = event.get("team") if isinstance(event.get("team"), dict) else {}
        team_name = team.get("name")
        if not isinstance(team_name, str):
            continue
        player = event.get("player") if isinstance(event.get("player"), dict) else {}
        location = event.get("location") if isinstance(event.get("location"), list) else []
        shot = event.get("shot") if isinstance(event.get("shot"), dict) else {}
        x = _as_float(location[0]) if len(location) > 0 else None
        y = _as_float(location[1]) if len(location) > 1 else None
        statsbomb_xg = shot.get("statsbomb_xg")
        rows.append(
            {
                "match_id": match_id,
                "event_id": str(event.get("id")),
                "event_index": _as_int(event.get("index")) or 0,
                "type_name": type_name,
                "period": _as_int(event.get("period")),
                "minute": _as_int(event.get("minute")),
                "team_id": _as_int(team.get("id")),
                "team_name": team_name,
                "player_name": player.get("name") if isinstance(player.get("name"), str) else None,
                "x": x,
                "y": y,
                "shot_type": _nested_name(shot, "type"),
                "shot_outcome": _nested_name(shot, "outcome"),
                "body_part": _nested_name(shot, "body_part"),
                "technique": _nested_name(shot, "technique"),
                "first_time": bool(shot.get("first_time")),
                "under_pressure": bool(event.get("under_pressure")),
                "statsbomb_xg": _as_float(statsbomb_xg),
                "play_pattern": _nested_name(event, "play_pattern"),
            }
        )
    return rows


def _signature(match_ids: list[int]) -> dict:
    total = 0
    for match_id in match_ids:
        total += event_path(match_id).stat().st_size
    return {"match_ids": match_ids, "bytes": total}


def _write_matches(records: list[dict]) -> None:
    rows = []
    for record in records:
        item = dict(record)
        item["match_date"] = date.fromisoformat(item["match_date"])
        rows.append(item)
    table = pa.Table.from_pylist(rows, schema=MATCH_SCHEMA)
    INTERIM.mkdir(parents=True, exist_ok=True)
    pq.write_table(table, MATCHES_PARQUET)


def _write_events(rows: list[dict]) -> None:
    table = pa.Table.from_pylist(rows, schema=EVENT_SCHEMA)
    pq.write_table(table, EVENTS_PARQUET)


def ingest(decisions: list[dict], force: bool = False) -> None:
    records = kept_match_records(decisions)
    match_ids = sorted(int(record["match_id"]) for record in records)
    signature = _signature(match_ids)
    if (
        not force
        and INGEST_SIGNATURE.exists()
        and MATCHES_PARQUET.exists()
        and EVENTS_PARQUET.exists()
        and json.loads(INGEST_SIGNATURE.read_text()) == signature
    ):
        log.info("reusing interim parquet (%s matches)", len(match_ids))
        return

    log.info("reading events for %s matches", len(match_ids))
    paths = [str(event_path(match_id)) for match_id in match_ids]
    rows: list[dict] = []
    failed: list[str] = []
    with ProcessPoolExecutor(max_workers=6) as pool:
        for index, result in enumerate(pool.map(extract_event_file, paths, chunksize=4), start=1):
            if isinstance(result, list):
                rows.extend(result)
            if index % 100 == 0 or index == len(paths):
                log.info("parsed %s/%s event files", index, len(paths))
    # pool.map raises on the first corrupt file. Retry that path in the parent
    # is handled by the caller re-running after a failed download. A raised
    # RuntimeError is enough.
    del failed
    if not rows:
        raise RuntimeError("event ingest produced no shots or own goals")
    _write_matches(records)
    _write_events(rows)
    INGEST_SIGNATURE.write_text(json.dumps(signature))
    shots = sum(1 for row in rows if row["type_name"] == "Shot")
    own_goals = sum(1 for row in rows if row["type_name"] != "Shot")
    log.info("ingested %s shot rows and %s own-goal rows", shots, own_goals)

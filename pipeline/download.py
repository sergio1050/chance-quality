"""Download the StatsBomb allowlist. Raw JSON stays on disk and out of git."""

from __future__ import annotations

import gzip
import json
import logging
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from pipeline.config import ALLOWLIST, BASE_URL, RAW, USER_AGENT, SeasonSpec
from pipeline.seasons import assert_catalog_name, decide_season

log = logging.getLogger("pipeline")


def competitions_path() -> Path:
    return RAW / "competitions.json"


def match_list_path(competition_id: int, season_id: int) -> Path:
    return RAW / "matches" / str(competition_id) / f"{season_id}.json"


def event_path(match_id: int) -> Path:
    return RAW / "events" / f"{match_id}.json"


def looks_downloaded(dest: Path) -> bool:
    if not dest.exists() or dest.stat().st_size < 50:
        return False
    with dest.open("rb") as handle:
        start = handle.read(1)
        handle.seek(max(dest.stat().st_size - 32, 0))
        tail = handle.read()
    return start in (b"[", b"{") and (b"]" in tail or b"}" in tail)


def fetch(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if looks_downloaded(dest):
        return
    last_error: Exception | None = None
    for attempt in range(5):
        tmp = dest.with_suffix(dest.suffix + ".part")
        try:
            request = urllib.request.Request(
                url,
                headers={"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"},
            )
            with urllib.request.urlopen(request, timeout=180) as response:
                blob = response.read()
                encoding = response.headers.get("Content-Encoding", "")
            if encoding == "gzip":
                blob = gzip.decompress(blob)
            if not blob.lstrip().startswith((b"[", b"{")):
                raise RuntimeError(f"payload from {url} is not JSON")
            tmp.write_bytes(blob)
            tmp.replace(dest)
            return
        except (urllib.error.URLError, TimeoutError, RuntimeError, OSError) as exc:
            last_error = exc
            if tmp.exists():
                tmp.unlink()
            time.sleep(min(2**attempt, 16))
    raise RuntimeError(f"failed to download {url}") from last_error


def _download_many(jobs: list[tuple[str, Path]]) -> None:
    pending = [(url, dest) for url, dest in jobs if not looks_downloaded(dest)]
    if not pending:
        log.info("event files already on disk (%s)", len(jobs))
        return
    log.info("downloading %s event files", len(pending))
    failures: list[tuple[str, Path, Exception]] = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        future_map = {pool.submit(fetch, url, dest): (url, dest) for url, dest in pending}
        finished = 0
        total = len(pending)
        for future in as_completed(future_map):
            finished += 1
            url, dest = future_map[future]
            try:
                future.result()
            except Exception as exc:
                failures.append((url, dest, exc))
            if finished % 25 == 0 or finished == total:
                log.info("event downloads %s/%s (%s failed so far)", finished, total, len(failures))
    if not failures:
        return
    log.info("retrying %s failed event downloads", len(failures))
    still: list[tuple[str, Exception]] = []
    for url, dest, _exc in failures:
        try:
            if dest.exists():
                dest.unlink()
            fetch(url, dest)
        except Exception as exc:
            still.append((url, exc))
    if still:
        url, exc = still[0]
        raise RuntimeError(f"{len(still)} event downloads failed. First: {url}: {exc}")


def _usable_matches(matches: list[dict]) -> list[dict]:
    usable = []
    for match in matches:
        if match.get("match_status") != "available":
            continue
        if match.get("home_score") is None or match.get("away_score") is None:
            continue
        usable.append(match)
    return usable


def _team_count(matches: list[dict]) -> int:
    teams: set[str] = set()
    for match in matches:
        teams.add(match["home_team"]["home_team_name"])
        teams.add(match["away_team"]["away_team_name"])
    return len(teams)


def prepare_raw(skip_download: bool = False) -> list[dict]:
    """Download the allowlist, then drop seasons that are not full schedules."""
    RAW.mkdir(parents=True, exist_ok=True)
    catalog_file = competitions_path()
    if not skip_download or not looks_downloaded(catalog_file):
        fetch(f"{BASE_URL}/competitions.json", catalog_file)
    catalog = json.loads(catalog_file.read_text())
    indexed = {(row["competition_id"], row["season_id"]): row for row in catalog}

    decisions: list[dict] = []
    kept_matches: list[tuple[dict, list[dict]]] = []
    for spec in ALLOWLIST:
        row = indexed.get((spec.competition_id, spec.season_id))
        if row is None:
            raise RuntimeError(
                f"competitions.json has no row for {spec.competition_id}/{spec.season_id}"
            )
        assert_catalog_name(spec, row["competition_name"])
        path = match_list_path(spec.competition_id, spec.season_id)
        if not skip_download or not looks_downloaded(path):
            fetch(f"{BASE_URL}/matches/{spec.competition_id}/{spec.season_id}.json", path)
        usable = _usable_matches(json.loads(path.read_text()))
        decision = decide_season(spec, len(usable), _team_count(usable))
        decision.update(
            {
                "competition_name": row["competition_name"],
                "season_name": row["season_name"],
                "country_name": row["country_name"],
            }
        )
        decisions.append(decision)
        log.info("%s %s — %s", row["competition_name"], row["season_name"], decision["reason"])
        if decision["keep"]:
            kept_matches.append((decision, usable))

    if not any(item["keep"] and item["split"] == "train" for item in decisions):
        raise RuntimeError("no full training season is available")
    missing_tests = [
        f"{item['competition_name']} {item['season_name']}"
        for item in decisions
        if item["role"] == "test" and not item["keep"]
    ]
    if missing_tests:
        raise RuntimeError("held-out tournaments are incomplete: " + ", ".join(missing_tests))

    jobs: list[tuple[str, Path]] = []
    for _decision, matches in kept_matches:
        for match in matches:
            match_id = int(match["match_id"])
            jobs.append((f"{BASE_URL}/events/{match_id}.json", event_path(match_id)))
    if not skip_download:
        _download_many(jobs)
    missing = [dest for _url, dest in jobs if not looks_downloaded(dest)]
    if missing:
        raise RuntimeError(f"{len(missing)} event files are missing, including {missing[0].name}")
    return decisions


def kept_match_records(decisions: list[dict]) -> list[dict]:
    """Reload kept matches from the match lists, with the season split attached."""
    records: list[dict] = []
    for decision in decisions:
        if not decision["keep"]:
            continue
        path = match_list_path(decision["competition_id"], decision["season_id"])
        usable = _usable_matches(json.loads(path.read_text()))
        if len(usable) != decision["match_count"]:
            raise RuntimeError(
                f"{decision['competition_name']} match list changed after the season gate"
            )
        for match in usable:
            records.append(_match_record(match, decision))
    return records


def _match_record(match: dict, decision: dict) -> dict:
    stage = match.get("competition_stage") or {}
    return {
        "match_id": int(match["match_id"]),
        "competition_id": int(decision["competition_id"]),
        "season_id": int(decision["season_id"]),
        "competition_name": decision["competition_name"],
        "season_name": decision["season_name"],
        "country_name": decision["country_name"],
        "match_date": match["match_date"],
        "competition_stage": stage.get("name"),
        "home_team_id": int(match["home_team"]["home_team_id"]),
        "home_team_name": match["home_team"]["home_team_name"],
        "away_team_id": int(match["away_team"]["away_team_id"]),
        "away_team_name": match["away_team"]["away_team_name"],
        "home_score": int(match["home_score"]),
        "away_score": int(match["away_score"]),
        "match_status": match.get("match_status"),
        "split": decision["split"],
    }


def spec_for(decision: dict) -> SeasonSpec:
    for spec in ALLOWLIST:
        if spec.competition_id == decision["competition_id"] and spec.season_id == decision["season_id"]:
            return spec
    raise KeyError((decision["competition_id"], decision["season_id"]))

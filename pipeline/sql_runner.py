"""Execute the SQL files that define the dataset."""

from __future__ import annotations

from pathlib import Path

import duckdb

from pipeline.config import SQL


def statements(script: str) -> list[str]:
    lines = []
    for line in script.splitlines():
        lines.append(line.split("--", 1)[0])
    parts = []
    for chunk in "\n".join(lines).split(";"):
        text = chunk.strip()
        if text:
            parts.append(text)
    return parts


def run_sql(con: duckdb.DuckDBPyConnection, path: Path) -> None:
    for statement in statements(path.read_text()):
        con.execute(statement)


def run_sql_name(con: duckdb.DuckDBPyConnection, name: str) -> None:
    run_sql(con, SQL / name)


def rows_as_dicts(con: duckdb.DuckDBPyConnection, query: str, params: list | None = None) -> list[dict]:
    cursor = con.execute(query, params or [])
    columns = [item[0] for item in cursor.description]
    return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]

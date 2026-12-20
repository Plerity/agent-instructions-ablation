"""SQLite connection and migration runner."""

from __future__ import annotations

from pathlib import Path
import sqlite3

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "migrations"
UP_MARKER = "-- migrate:up"
DOWN_MARKER = "-- migrate:down"


def connect(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _up_section(text: str) -> str:
    if UP_MARKER not in text:
        return text
    after = text.split(UP_MARKER, 1)[1]
    return after.split(DOWN_MARKER, 1)[0]


def apply_migrations(conn: sqlite3.Connection, directory: Path | None = None) -> list[str]:
    """Apply every migration file not yet recorded, in file name order. Returns the names applied."""
    folder = directory or MIGRATIONS_DIR
    conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations (name TEXT PRIMARY KEY)")
    done = {row[0] for row in conn.execute("SELECT name FROM schema_migrations")}
    applied: list[str] = []
    for path in sorted(folder.glob("*.sql")):
        if path.name in done:
            continue
        conn.executescript(_up_section(path.read_text(encoding="utf-8")))
        conn.execute("INSERT INTO schema_migrations (name) VALUES (?)", (path.name,))
        conn.commit()
        applied.append(path.name)
    return applied


if __name__ == "__main__":
    from orderdesk.config import get_settings

    connection = connect(get_settings().db_path)
    for name in apply_migrations(connection):
        print("applied", name)

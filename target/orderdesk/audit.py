"""Audit log. Every service function that writes calls record()."""

from __future__ import annotations

import json
import sqlite3
from typing import Any


def record(
    conn: sqlite3.Connection,
    actor: str,
    action: str,
    entity: str,
    entity_id: int,
    detail: dict[str, Any] | None = None,
) -> None:
    """Add one audit row. It does not commit: the caller's transaction owns that."""
    conn.execute(
        "INSERT INTO audit_log (actor, action, entity, entity_id, detail) VALUES (?, ?, ?, ?, ?)",
        (actor, action, entity, entity_id, json.dumps(detail, sort_keys=True) if detail else None),
    )


def list_entries(conn: sqlite3.Connection, entity: str | None = None, entity_id: int | None = None) -> list[dict[str, Any]]:
    sql = "SELECT * FROM audit_log WHERE 1 = 1"
    args: list[Any] = []
    if entity is not None:
        sql += " AND entity = ?"
        args.append(entity)
    if entity_id is not None:
        sql += " AND entity_id = ?"
        args.append(entity_id)
    sql += " ORDER BY id"
    return [dict(row) for row in conn.execute(sql, args)]

from __future__ import annotations

import sqlite3
from typing import Any


def insert_refund(conn: sqlite3.Connection, order_id: int, amount_cents: int, reason: str) -> int:
    cursor = conn.execute(
        "INSERT INTO refunds (order_id, amount_cents, reason) VALUES (?, ?, ?)",
        (order_id, amount_cents, reason),
    )
    return int(cursor.lastrowid)


def refunds_for_order(conn: sqlite3.Connection, order_id: int) -> list[dict[str, Any]]:
    rows = conn.execute("SELECT * FROM refunds WHERE order_id = ? ORDER BY id", (order_id,))
    return [dict(row) for row in rows]


def refunded_cents(conn: sqlite3.Connection, order_id: int) -> int:
    row = conn.execute("SELECT COALESCE(SUM(amount_cents), 0) FROM refunds WHERE order_id = ?", (order_id,)).fetchone()
    return int(row[0])

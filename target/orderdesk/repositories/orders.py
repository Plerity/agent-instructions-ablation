from __future__ import annotations

import sqlite3
from typing import Any


def insert_order(conn: sqlite3.Connection, customer_id: int, subtotal_cents: int, tax_cents: int, total_cents: int) -> int:
    cursor = conn.execute(
        "INSERT INTO orders (customer_id, subtotal_cents, tax_cents, total_cents) VALUES (?, ?, ?, ?)",
        (customer_id, subtotal_cents, tax_cents, total_cents),
    )
    return int(cursor.lastrowid)


def insert_item(conn: sqlite3.Connection, order_id: int, sku: str, quantity: int, unit_price_cents: int) -> int:
    cursor = conn.execute(
        "INSERT INTO order_items (order_id, sku, quantity, unit_price_cents) VALUES (?, ?, ?, ?)",
        (order_id, sku, quantity, unit_price_cents),
    )
    return int(cursor.lastrowid)


def get_order_row(conn: sqlite3.Connection, order_id: int) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    return dict(row) if row else None


def items_for_order(conn: sqlite3.Connection, order_id: int) -> list[dict[str, Any]]:
    rows = conn.execute("SELECT * FROM order_items WHERE order_id = ? ORDER BY id", (order_id,))
    return [dict(row) for row in rows]


def list_order_rows(
    conn: sqlite3.Connection,
    customer_id: int | None = None,
    status: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[dict[str, Any]]:
    sql = "SELECT * FROM orders WHERE 1 = 1"
    args: list[Any] = []
    if status is not None:
        sql += " AND status = ?"
        args.append(status)
    if customer_id is not None:
        sql += " AND customer_id = ?"
        args.append(customer_id)
    sql += " ORDER BY id LIMIT ? OFFSET ?"
    args.extend([limit, offset])
    return [dict(row) for row in conn.execute(sql, args)]


def update_status(conn: sqlite3.Connection, order_id: int, status: str) -> None:
    conn.execute(
        "UPDATE orders SET status = ?, updated_at = datetime('now') WHERE id = ?",
        (status, order_id),
    )

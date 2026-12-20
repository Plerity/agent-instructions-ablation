from __future__ import annotations

import sqlite3
from typing import Any


def insert_customer(conn: sqlite3.Connection, email: str, name: str) -> int:
    cursor = conn.execute("INSERT INTO customers (email, name) VALUES (?, ?)", (email, name))
    return int(cursor.lastrowid)


def get_customer(conn: sqlite3.Connection, customer_id: int) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM customers WHERE id = ?", (customer_id,)).fetchone()
    return dict(row) if row else None


def find_by_email(conn: sqlite3.Connection, email: str) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM customers WHERE email = ?", (email,)).fetchone()
    return dict(row) if row else None


def list_customers(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    return [dict(row) for row in conn.execute("SELECT * FROM customers ORDER BY id")]


def update_name(conn: sqlite3.Connection, customer_id: int, name: str) -> None:
    conn.execute("UPDATE customers SET name = ? WHERE id = ?", (name, customer_id))

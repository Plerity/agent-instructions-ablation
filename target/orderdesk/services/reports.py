"""Read-only reports."""

from __future__ import annotations

import sqlite3
from typing import Any


def daily_revenue_cents(conn: sqlite3.Connection, day: str) -> int:
    """Sum of order totals created on the given day (YYYY-MM-DD) that are no longer open."""
    row = conn.execute(
        "SELECT COALESCE(SUM(total_cents), 0) FROM orders WHERE date(created_at) = ? AND status != 'open'",
        (day,),
    ).fetchone()
    return int(row[0])


def top_customers(conn: sqlite3.Connection, limit: int = 5) -> list[dict[str, Any]]:
    """Customers ranked by the sum of their paid and shipped order totals."""
    rows = conn.execute(
        "SELECT c.id AS customer_id, c.name AS name, SUM(o.total_cents) AS spent_cents "
        "FROM customers c JOIN orders o ON o.customer_id = c.id "
        "WHERE o.status IN ('paid', 'shipped') GROUP BY c.id ORDER BY spent_cents DESC, c.id LIMIT ?",
        (limit,),
    )
    return [dict(row) for row in rows]

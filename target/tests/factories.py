"""Test data builders. They write through the repositories, so no audit rows are created."""

from __future__ import annotations

import itertools
import sqlite3
from typing import Any

from orderdesk.repositories import customers as customers_repo
from orderdesk.repositories import orders as orders_repo
from orderdesk.services import orders as orders_service

_counter = itertools.count(1)


def make_customer(conn: sqlite3.Connection, email: str | None = None, name: str = "Test Customer") -> dict[str, Any]:
    address = email or f"customer{next(_counter)}@example.com"
    customer_id = customers_repo.insert_customer(conn, address, name)
    conn.commit()
    return {"id": customer_id, "email": address, "name": name}


def make_order(
    conn: sqlite3.Connection,
    customer_id: int | None = None,
    items: list[dict[str, Any]] | None = None,
    status: str = "open",
) -> dict[str, Any]:
    owner = customer_id if customer_id is not None else make_customer(conn)["id"]
    lines = items or [{"sku": "SKU-1", "quantity": 2, "unit_price_cents": 1250}]
    order = orders_service.create_order(conn, owner, lines, actor="tests")
    if status != "open":
        with conn:
            orders_repo.update_status(conn, order["id"], status)
        order = orders_service.get_order(conn, order["id"])
    return order

from __future__ import annotations

import sqlite3
from typing import Any

from orderdesk import audit
from orderdesk.errors import NotFound, ValidationError
from orderdesk.repositories import customers as customers_repo


def create_customer(conn: sqlite3.Connection, email: str, name: str, actor: str) -> dict[str, Any]:
    if "@" not in email:
        raise ValidationError("email must contain @")
    if not name.strip():
        raise ValidationError("name is required")
    if customers_repo.find_by_email(conn, email) is not None:
        raise ValidationError("email already registered")
    with conn:
        customer_id = customers_repo.insert_customer(conn, email, name.strip())
        audit.record(conn, actor, "customer.created", "customer", customer_id, {"email": email})
    return get_customer(conn, customer_id)


def get_customer(conn: sqlite3.Connection, customer_id: int) -> dict[str, Any]:
    customer = customers_repo.get_customer(conn, customer_id)
    if customer is None:
        raise NotFound(f"customer {customer_id} not found")
    return customer


def list_customers(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    return customers_repo.list_customers(conn)


def rename_customer(conn: sqlite3.Connection, customer_id: int, name: str, actor: str) -> dict[str, Any]:
    if not name.strip():
        raise ValidationError("name is required")
    get_customer(conn, customer_id)
    with conn:
        customers_repo.update_name(conn, customer_id, name.strip())
        audit.record(conn, actor, "customer.renamed", "customer", customer_id, {"name": name.strip()})
    return get_customer(conn, customer_id)

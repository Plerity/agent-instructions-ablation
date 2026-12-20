from __future__ import annotations

import sqlite3
from typing import Any

from orderdesk import audit, money
from orderdesk.config import get_settings
from orderdesk.errors import NotFound, OrderStateError, ValidationError
from orderdesk.http import get_json
from orderdesk.repositories import customers as customers_repo
from orderdesk.repositories import orders as orders_repo


def create_order(conn: sqlite3.Connection, customer_id: int, items: list[dict[str, Any]], actor: str) -> dict[str, Any]:
    """Create an open order. Each item has sku, quantity and unit_price_cents."""
    if customers_repo.get_customer(conn, customer_id) is None:
        raise NotFound(f"customer {customer_id} not found")
    if not items:
        raise ValidationError("an order needs at least one item")
    subtotal_cents = 0
    for item in items:
        if item["quantity"] <= 0:
            raise ValidationError("quantity must be positive")
        subtotal_cents += item["quantity"] * item["unit_price_cents"]
    tax_cents = money.apply_bps(subtotal_cents, get_settings().tax_rate_bps)
    with conn:
        order_id = orders_repo.insert_order(conn, customer_id, subtotal_cents, tax_cents, subtotal_cents + tax_cents)
        for item in items:
            orders_repo.insert_item(conn, order_id, item["sku"], item["quantity"], item["unit_price_cents"])
        audit.record(conn, actor, "order.created", "order", order_id, {"total_cents": subtotal_cents + tax_cents})
    return get_order(conn, order_id)


def get_order(conn: sqlite3.Connection, order_id: int) -> dict[str, Any]:
    order = orders_repo.get_order_row(conn, order_id)
    if order is None:
        raise NotFound(f"order {order_id} not found")
    order["items"] = orders_repo.items_for_order(conn, order_id)
    return order


def list_orders(
    conn: sqlite3.Connection,
    customer_id: int | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> list[dict[str, Any]]:
    return orders_repo.list_order_rows(conn, customer_id, status, limit=page_size, offset=max(page - 1, 0) * page_size)


def _transition(conn: sqlite3.Connection, order_id: int, allowed_from: tuple[str, ...], new_status: str, actor: str) -> dict[str, Any]:
    order = get_order(conn, order_id)
    if order["status"] not in allowed_from:
        raise OrderStateError(f"cannot move an order from {order['status']} to {new_status}")
    with conn:
        orders_repo.update_status(conn, order_id, new_status)
        audit.record(conn, actor, f"order.{new_status}", "order", order_id, {"from": order["status"]})
    return get_order(conn, order_id)


def mark_paid(conn: sqlite3.Connection, order_id: int, actor: str) -> dict[str, Any]:
    return _transition(conn, order_id, ("open",), "paid", actor)


def ship_order(conn: sqlite3.Connection, order_id: int, actor: str) -> dict[str, Any]:
    return _transition(conn, order_id, ("paid",), "shipped", actor)


def cancel_order(conn: sqlite3.Connection, order_id: int, actor: str) -> dict[str, Any]:
    return _transition(conn, order_id, ("open", "paid", "shipped"), "cancelled", actor)


def estimate_shipping(conn: sqlite3.Connection, order_id: int) -> int:
    """Ask the warehouse service what shipping costs for this order, in cents."""
    get_order(conn, order_id)
    base = get_settings().warehouse_url
    if not base:
        raise ValidationError("warehouse service is not configured")
    answer = get_json(f"{base}/rates?order_id={order_id}")
    return int(answer["shipping_cents"])

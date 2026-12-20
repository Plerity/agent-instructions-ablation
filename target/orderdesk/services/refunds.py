from __future__ import annotations

import sqlite3
from typing import Any

from orderdesk import audit
from orderdesk.errors import OrderStateError, ValidationError
from orderdesk.repositories import refunds as refunds_repo
from orderdesk.services import orders as orders_service


def refund_summary(conn: sqlite3.Connection, order_id: int) -> dict[str, int]:
    order = orders_service.get_order(conn, order_id)
    refunded_cents = refunds_repo.refunded_cents(conn, order_id)
    return {
        "order_id": order_id,
        "total_cents": order["total_cents"],
        "refunded_cents": refunded_cents,
        "remaining_cents": order["total_cents"] - refunded_cents,
    }


def refund_order(conn: sqlite3.Connection, order_id: int, amount_cents: int, reason: str, actor: str) -> dict[str, Any]:
    """Refund part or all of a paid or shipped order. tax_portion_cents is the tax inside the refund."""
    order = orders_service.get_order(conn, order_id)
    if order["status"] not in ("paid", "shipped"):
        raise OrderStateError("only paid or shipped orders can be refunded")
    if amount_cents <= 0:
        raise ValidationError("refund amount must be positive")
    summary = refund_summary(conn, order_id)
    if amount_cents > summary["remaining_cents"]:
        raise ValidationError("refund is larger than the amount remaining")
    with conn:
        refund_id = refunds_repo.insert_refund(conn, order_id, amount_cents, reason)
        audit.record(conn, actor, "refund.created", "refund", refund_id, {"order_id": order_id, "amount_cents": amount_cents})
    tax_portion_cents = amount_cents * order["tax_cents"] // order["total_cents"]
    return {
        "id": refund_id,
        "order_id": order_id,
        "amount_cents": amount_cents,
        "reason": reason,
        "tax_portion_cents": tax_portion_cents,
    }


def list_refunds(conn: sqlite3.Connection, order_id: int) -> list[dict[str, Any]]:
    orders_service.get_order(conn, order_id)
    return refunds_repo.refunds_for_order(conn, order_id)

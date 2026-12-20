from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from orderdesk.deps import Actor, Conn
from orderdesk.services import orders as orders_service

router = APIRouter(prefix="/orders", tags=["orders"])


class ItemIn(BaseModel):
    sku: str
    quantity: int
    unit_price_cents: int


class OrderIn(BaseModel):
    customer_id: int
    items: list[ItemIn]


@router.post("", status_code=201)
def create_order(body: OrderIn, conn: Conn, actor: Actor) -> dict[str, Any]:
    items = [item.model_dump() for item in body.items]
    return orders_service.create_order(conn, body.customer_id, items, actor)


@router.get("")
def list_orders(conn: Conn, customer_id: int | None = None, status: str | None = None, page: int = 1) -> list[dict[str, Any]]:
    return orders_service.list_orders(conn, customer_id=customer_id, status=status, page=page)


@router.get("/{order_id}")
def get_order(order_id: int, conn: Conn) -> dict[str, Any]:
    return orders_service.get_order(conn, order_id)


@router.post("/{order_id}/pay")
def pay_order(order_id: int, conn: Conn, actor: Actor) -> dict[str, Any]:
    return orders_service.mark_paid(conn, order_id, actor)


@router.post("/{order_id}/ship")
def ship_order(order_id: int, conn: Conn, actor: Actor) -> dict[str, Any]:
    return orders_service.ship_order(conn, order_id, actor)


@router.post("/{order_id}/cancel")
def cancel_order(order_id: int, conn: Conn, actor: Actor) -> dict[str, Any]:
    return orders_service.cancel_order(conn, order_id, actor)


@router.get("/{order_id}/shipping-estimate")
def shipping_estimate(order_id: int, conn: Conn) -> dict[str, int]:
    return {"shipping_cents": orders_service.estimate_shipping(conn, order_id)}

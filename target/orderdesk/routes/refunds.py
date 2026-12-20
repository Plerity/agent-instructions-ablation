from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from orderdesk.deps import Actor, Conn
from orderdesk.services import refunds as refunds_service

router = APIRouter(prefix="/orders/{order_id}/refunds", tags=["refunds"])


class RefundIn(BaseModel):
    amount_cents: int
    reason: str


@router.post("", status_code=201)
def create_refund(order_id: int, body: RefundIn, conn: Conn, actor: Actor) -> dict[str, Any]:
    return refunds_service.refund_order(conn, order_id, body.amount_cents, body.reason, actor)


@router.get("")
def list_refunds(order_id: int, conn: Conn) -> list[dict[str, Any]]:
    return refunds_service.list_refunds(conn, order_id)

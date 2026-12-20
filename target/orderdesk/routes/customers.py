from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from orderdesk.deps import Actor, Conn
from orderdesk.services import customers as customers_service

router = APIRouter(prefix="/customers", tags=["customers"])


class CustomerIn(BaseModel):
    email: str
    name: str


@router.post("", status_code=201)
def create_customer(body: CustomerIn, conn: Conn, actor: Actor) -> dict[str, Any]:
    return customers_service.create_customer(conn, body.email, body.name, actor)


@router.get("/{customer_id}")
def get_customer(customer_id: int, conn: Conn) -> dict[str, Any]:
    return customers_service.get_customer(conn, customer_id)


@router.get("")
def list_customers(conn: Conn) -> list[dict[str, Any]]:
    return customers_service.list_customers(conn)

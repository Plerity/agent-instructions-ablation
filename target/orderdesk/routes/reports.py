from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from orderdesk.deps import Conn
from orderdesk.services import reports as reports_service

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/daily-revenue")
def daily_revenue(day: str, conn: Conn) -> dict[str, Any]:
    return {"day": day, "revenue_cents": reports_service.daily_revenue_cents(conn, day)}


@router.get("/top-customers")
def top_customers(conn: Conn, limit: int = 5) -> list[dict[str, Any]]:
    return reports_service.top_customers(conn, limit)

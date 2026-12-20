"""Application factory."""

from __future__ import annotations

import sqlite3

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from orderdesk.errors import NotFound, OrderDeskError, OrderStateError, ValidationError
from orderdesk.routes import customers, orders, refunds, reports

STATUS_BY_ERROR = {NotFound: 404, ValidationError: 422, OrderStateError: 409}


def create_app(conn: sqlite3.Connection) -> FastAPI:
    app = FastAPI(title="orderdesk")
    app.state.conn = conn

    @app.exception_handler(OrderDeskError)
    def handle_error(request: Request, exc: OrderDeskError) -> JSONResponse:
        return JSONResponse(status_code=STATUS_BY_ERROR.get(type(exc), 400), content={"detail": str(exc)})

    for module in (customers, orders, refunds, reports):
        app.include_router(module.router)
    return app

"""Request dependencies shared by the route modules. Routes import Conn and Actor from here."""

from __future__ import annotations

import sqlite3
from typing import Annotated

from fastapi import Depends, Header, Request


def get_conn(request: Request) -> sqlite3.Connection:
    return request.app.state.conn


def get_actor(x_actor: str = Header(default="api")) -> str:
    return x_actor


Conn = Annotated[sqlite3.Connection, Depends(get_conn)]
Actor = Annotated[str, Depends(get_actor)]

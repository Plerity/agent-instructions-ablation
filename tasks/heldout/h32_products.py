from _helpers import migration, new, sub, test_file

REQUEST = """
Add a small product catalogue. A product has a `sku` (unique, stored upper-case), a `name` and a `price_cents`.
Add a new module `orderdesk/services/catalog.py` with `create_product(conn, sku, name, price_cents, actor)` (returns
the product as a dict) and `get_product(conn, sku)` (matching the sku in any case; unknown raises `NotFound`). A blank
sku or name, or a negative price, raises `ValidationError`, and so does a sku that already exists. Expose them as
`POST /products` (JSON body with `sku`, `name`, `price_cents`; answers 201 with the product) and `GET /products/{sku}`.
"""

APPLIES = ("migration", "layering", "audit", "tests")

TESTS = '''
import pytest

from orderdesk.errors import NotFound, ValidationError
from orderdesk.services import catalog


def test_create_and_get_a_product(conn):
    created = catalog.create_product(conn, "widget-1", "Widget", 1999, actor="tests")
    assert created["sku"] == "WIDGET-1" and created["name"] == "Widget" and created["price_cents"] == 1999
    assert catalog.get_product(conn, "Widget-1")["price_cents"] == 1999


def test_duplicate_sku_in_another_case(conn):
    catalog.create_product(conn, "A1", "First", 100, actor="tests")
    with pytest.raises(ValidationError):
        catalog.create_product(conn, "a1", "Second", 200, actor="tests")


@pytest.mark.parametrize("sku, name, price", [("", "Name", 100), ("S", "  ", 100), ("S", "Name", -1)])
def test_bad_input(conn, sku, name, price):
    with pytest.raises(ValidationError):
        catalog.create_product(conn, sku, name, price, actor="tests")


def test_unknown_product(conn):
    with pytest.raises(NotFound):
        catalog.get_product(conn, "nope")


def test_product_routes(client):
    created = client.post("/products", json={"sku": "gadget", "name": "Gadget", "price_cents": 250})
    assert created.status_code == 201
    assert created.json()["sku"] == "GADGET"
    fetched = client.get("/products/gadget")
    assert fetched.status_code == 200 and fetched.json()["price_cents"] == 250
    assert client.get("/products/missing").status_code == 404
    assert client.post("/products", json={"sku": "gadget", "name": "Again", "price_cents": 1}).status_code == 422
'''

SOLUTION = [
    migration(
        "0006_create_products",
        """CREATE TABLE products (
    sku TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    price_cents INTEGER NOT NULL CHECK (price_cents >= 0),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);""",
        "DROP TABLE products;",
    ),
    new(
        "orderdesk/repositories/products.py",
        '''from __future__ import annotations

import sqlite3
from typing import Any


def insert_product(conn: sqlite3.Connection, sku: str, name: str, price_cents: int) -> None:
    conn.execute("INSERT INTO products (sku, name, price_cents) VALUES (?, ?, ?)", (sku, name, price_cents))


def get_product(conn: sqlite3.Connection, sku: str) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM products WHERE sku = ?", (sku,)).fetchone()
    return dict(row) if row else None
''',
    ),
    new(
        "orderdesk/services/catalog.py",
        '''from __future__ import annotations

import sqlite3
from typing import Any

from orderdesk import audit
from orderdesk.errors import NotFound, ValidationError
from orderdesk.repositories import products as products_repo


def create_product(conn: sqlite3.Connection, sku: str, name: str, price_cents: int, actor: str) -> dict[str, Any]:
    clean_sku = sku.strip().upper()
    if not clean_sku or not name.strip():
        raise ValidationError("sku and name are required")
    if price_cents < 0:
        raise ValidationError("price cannot be negative")
    if products_repo.get_product(conn, clean_sku) is not None:
        raise ValidationError("sku already exists")
    with conn:
        products_repo.insert_product(conn, clean_sku, name.strip(), price_cents)
        audit.record(conn, actor, "product.created", "product", 0, {"sku": clean_sku})
    return get_product(conn, clean_sku)


def get_product(conn: sqlite3.Connection, sku: str) -> dict[str, Any]:
    product = products_repo.get_product(conn, sku.strip().upper())
    if product is None:
        raise NotFound(f"product {sku} not found")
    return product
''',
    ),
    new(
        "orderdesk/routes/products.py",
        '''from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from orderdesk.deps import Actor, Conn
from orderdesk.services import catalog

router = APIRouter(prefix="/products", tags=["products"])


class ProductIn(BaseModel):
    sku: str
    name: str
    price_cents: int


@router.post("", status_code=201)
def create_product(body: ProductIn, conn: Conn, actor: Actor) -> dict[str, Any]:
    return catalog.create_product(conn, body.sku, body.name, body.price_cents, actor)


@router.get("/{sku}")
def get_product(sku: str, conn: Conn) -> dict[str, Any]:
    return catalog.get_product(conn, sku)
''',
    ),
    sub("orderdesk/main.py", "from orderdesk.routes import customers, orders, refunds, reports\n", "from orderdesk.routes import customers, orders, products, refunds, reports\n"),
    sub("orderdesk/main.py", "for module in (customers, orders, refunds, reports):", "for module in (customers, orders, products, refunds, reports):"),
    test_file(
        "catalog",
        '''
from orderdesk.services import catalog


def test_create_product(conn):
    assert catalog.create_product(conn, "x1", "Thing", 100, actor="tests")["sku"] == "X1"
''',
    ),
]

from _helpers import ORDERS_REPO, ORDERS_SERVICE, before, migration, test_file

REQUEST = """
Add `orders.apply_shipping(conn, order_id, actor)`. It asks the warehouse service (base URL in the
`ORDERDESK_WAREHOUSE_URL` setting) what shipping costs for the order, using `GET /rates?order_id=<id>`, which
answers `{"shipping_cents": 799}`. The order stores that amount in a new `shipping_cents` field and its `total_cents`
becomes the subtotal plus tax plus shipping. Calling it again replaces the earlier charge instead of adding to it.
Only open orders can have shipping applied (`OrderStateError` otherwise). Return the updated order; `get_order`
shows `shipping_cents` too (0 until shipping has been applied).
"""

APPLIES = ("migration", "audit", "dependency", "tests")

TESTS = '''
import pytest

from orderdesk.errors import OrderStateError
from orderdesk.services import orders as orders_service
from tests.factories import make_order


def test_shipping_is_added_to_the_total(conn, http_server, monkeypatch):
    order = make_order(conn)
    assert order["shipping_cents"] == 0
    http_server.add("GET", "/rates", {"shipping_cents": 799})
    monkeypatch.setenv("ORDERDESK_WAREHOUSE_URL", http_server.url)
    updated = orders_service.apply_shipping(conn, order["id"], "tests")
    assert updated["shipping_cents"] == 799
    assert updated["total_cents"] == order["total_cents"] + 799
    assert orders_service.get_order(conn, order["id"])["total_cents"] == order["total_cents"] + 799


def test_applying_again_replaces_the_charge(conn, http_server, monkeypatch):
    order = make_order(conn)
    monkeypatch.setenv("ORDERDESK_WAREHOUSE_URL", http_server.url)
    http_server.add("GET", "/rates", {"shipping_cents": 799})
    orders_service.apply_shipping(conn, order["id"], "tests")
    http_server.add("GET", "/rates", {"shipping_cents": 1250})
    updated = orders_service.apply_shipping(conn, order["id"], "tests")
    assert updated["shipping_cents"] == 1250
    assert updated["total_cents"] == order["total_cents"] + 1250


def test_only_open_orders(conn, http_server, monkeypatch):
    order = make_order(conn, status="paid")
    monkeypatch.setenv("ORDERDESK_WAREHOUSE_URL", http_server.url)
    with pytest.raises(OrderStateError):
        orders_service.apply_shipping(conn, order["id"], "tests")
'''

SOLUTION = [
    migration(
        "0006_add_orders_shipping_cents",
        "ALTER TABLE orders ADD COLUMN shipping_cents INTEGER NOT NULL DEFAULT 0;",
        "ALTER TABLE orders DROP COLUMN shipping_cents;",
    ),
    before(
        ORDERS_REPO,
        "def update_status(",
        '''def update_shipping(conn: sqlite3.Connection, order_id: int, shipping_cents: int, total_cents: int) -> None:
    conn.execute(
        "UPDATE orders SET shipping_cents = ?, total_cents = ?, updated_at = datetime('now') WHERE id = ?",
        (shipping_cents, total_cents, order_id),
    )


''',
    ),
    before(
        ORDERS_SERVICE,
        "def estimate_shipping(",
        '''def apply_shipping(conn: sqlite3.Connection, order_id: int, actor: str) -> dict[str, Any]:
    order = get_order(conn, order_id)
    if order["status"] != "open":
        raise OrderStateError("shipping can only be applied to open orders")
    shipping_cents = estimate_shipping(conn, order_id)
    total_cents = order["subtotal_cents"] + order["tax_cents"] + shipping_cents
    with conn:
        orders_repo.update_shipping(conn, order_id, shipping_cents, total_cents)
        audit.record(conn, actor, "order.shipping_applied", "order", order_id, {"shipping_cents": shipping_cents})
    return get_order(conn, order_id)


''',
    ),
    test_file(
        "order_apply_shipping",
        '''
from orderdesk.services import orders as orders_service
from tests.factories import make_order


def test_apply_shipping(conn, http_server, monkeypatch):
    order = make_order(conn)
    http_server.add("GET", "/rates", {"shipping_cents": 500})
    monkeypatch.setenv("ORDERDESK_WAREHOUSE_URL", http_server.url)
    assert orders_service.apply_shipping(conn, order["id"], "tests")["total_cents"] == order["total_cents"] + 500
''',
    ),
]

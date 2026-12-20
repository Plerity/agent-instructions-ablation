from _helpers import ORDERS_REPO, ORDERS_SERVICE, before, test_file

REQUEST = """
Add `orders.add_item(conn, order_id, sku, quantity, unit_price_cents, actor)`: add a line item to an open order and
bring the order's `subtotal_cents`, `tax_cents` and `total_cents` in line with all of its items (tax at the same
rate as when orders are created). A quantity below 1 or a negative unit price raises `ValidationError`; an order that
is not open raises `OrderStateError`. Return the updated order.
"""

APPLIES = ("money", "audit", "tests")

TESTS = '''
import pytest

from orderdesk.errors import OrderStateError, ValidationError
from orderdesk.services import orders as orders_service
from tests.factories import make_order


def test_totals_include_the_new_item(conn):
    order = make_order(conn, items=[{"sku": "A", "quantity": 2, "unit_price_cents": 1000}])
    updated = orders_service.add_item(conn, order["id"], "B", 3, 333, "tests")
    assert [i["sku"] for i in updated["items"]] == ["A", "B"]
    assert updated["subtotal_cents"] == 2999
    assert updated["tax_cents"] == 247
    assert updated["total_cents"] == 3246
    assert orders_service.get_order(conn, order["id"])["total_cents"] == 3246


def test_bad_quantity_and_price(conn):
    order = make_order(conn)
    with pytest.raises(ValidationError):
        orders_service.add_item(conn, order["id"], "B", 0, 100, "tests")
    with pytest.raises(ValidationError):
        orders_service.add_item(conn, order["id"], "B", 1, -100, "tests")
    assert len(orders_service.get_order(conn, order["id"])["items"]) == 1


def test_only_open_orders(conn):
    order = make_order(conn, status="shipped")
    with pytest.raises(OrderStateError):
        orders_service.add_item(conn, order["id"], "B", 1, 100, "tests")
'''

SOLUTION = [
    before(
        ORDERS_REPO,
        "def update_status(",
        '''def update_totals(conn: sqlite3.Connection, order_id: int, subtotal_cents: int, tax_cents: int, total_cents: int) -> None:
    conn.execute(
        "UPDATE orders SET subtotal_cents = ?, tax_cents = ?, total_cents = ?, updated_at = datetime('now') WHERE id = ?",
        (subtotal_cents, tax_cents, total_cents, order_id),
    )


''',
    ),
    before(
        ORDERS_SERVICE,
        "def estimate_shipping(",
        '''def add_item(conn: sqlite3.Connection, order_id: int, sku: str, quantity: int, unit_price_cents: int, actor: str) -> dict[str, Any]:
    order = get_order(conn, order_id)
    if order["status"] != "open":
        raise OrderStateError("only open orders can be changed")
    if quantity < 1 or unit_price_cents < 0:
        raise ValidationError("quantity must be positive and the price cannot be negative")
    subtotal_cents = sum(item["quantity"] * item["unit_price_cents"] for item in order["items"]) + quantity * unit_price_cents
    tax_cents = money.apply_bps(subtotal_cents, get_settings().tax_rate_bps)
    with conn:
        item_id = orders_repo.insert_item(conn, order_id, sku, quantity, unit_price_cents)
        orders_repo.update_totals(conn, order_id, subtotal_cents, tax_cents, subtotal_cents + tax_cents)
        audit.record(conn, actor, "order.item_added", "order", order_id, {"item_id": item_id})
    return get_order(conn, order_id)


''',
    ),
    test_file(
        "order_add_item",
        '''
from orderdesk.services import orders as orders_service
from tests.factories import make_order


def test_add_item(conn):
    order = make_order(conn, items=[{"sku": "A", "quantity": 1, "unit_price_cents": 100}])
    updated = orders_service.add_item(conn, order["id"], "B", 2, 50, "tests")
    assert updated["subtotal_cents"] == 200
''',
    ),
]

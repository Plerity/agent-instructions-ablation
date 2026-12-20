from _helpers import ORDERS_REPO, ORDERS_SERVICE, before, test_file

REQUEST = """
Add `orders.remove_item(conn, order_id, item_id, actor)`: remove one line item from an open order and bring the
order's `subtotal_cents`, `tax_cents` and `total_cents` back in line with the items that are left (tax at the same
rate as when orders are created). Removing the last remaining item raises `ValidationError`; an item that does not
belong to the order raises `NotFound`; an order that is not open raises `OrderStateError`. Return the updated order.
"""

APPLIES = ("money", "audit", "tests")

TESTS = '''
import pytest

from orderdesk.errors import NotFound, OrderStateError, ValidationError
from orderdesk.services import orders as orders_service
from tests.factories import make_order

ITEMS = [
    {"sku": "A", "quantity": 2, "unit_price_cents": 1000},
    {"sku": "B", "quantity": 1, "unit_price_cents": 500},
]


def test_totals_follow_the_remaining_items(conn):
    order = make_order(conn, items=ITEMS)
    updated = orders_service.remove_item(conn, order["id"], order["items"][1]["id"], "tests")
    assert [i["sku"] for i in updated["items"]] == ["A"]
    assert updated["subtotal_cents"] == 2000
    assert updated["tax_cents"] == 165
    assert updated["total_cents"] == 2165
    assert orders_service.get_order(conn, order["id"])["total_cents"] == 2165


def test_cannot_remove_the_last_item(conn):
    order = make_order(conn, items=ITEMS[:1])
    with pytest.raises(ValidationError):
        orders_service.remove_item(conn, order["id"], order["items"][0]["id"], "tests")


def test_item_of_another_order(conn):
    mine = make_order(conn, items=ITEMS)
    other = make_order(conn, items=ITEMS)
    with pytest.raises(NotFound):
        orders_service.remove_item(conn, mine["id"], other["items"][0]["id"], "tests")


def test_only_open_orders(conn):
    order = make_order(conn, items=ITEMS, status="paid")
    with pytest.raises(OrderStateError):
        orders_service.remove_item(conn, order["id"], order["items"][0]["id"], "tests")
'''

SOLUTION = [
    before(
        ORDERS_REPO,
        "def update_status(",
        '''def delete_item(conn: sqlite3.Connection, item_id: int) -> None:
    conn.execute("DELETE FROM order_items WHERE id = ?", (item_id,))


def update_totals(conn: sqlite3.Connection, order_id: int, subtotal_cents: int, tax_cents: int, total_cents: int) -> None:
    conn.execute(
        "UPDATE orders SET subtotal_cents = ?, tax_cents = ?, total_cents = ?, updated_at = datetime('now') WHERE id = ?",
        (subtotal_cents, tax_cents, total_cents, order_id),
    )


''',
    ),
    before(
        ORDERS_SERVICE,
        "def estimate_shipping(",
        '''def remove_item(conn: sqlite3.Connection, order_id: int, item_id: int, actor: str) -> dict[str, Any]:
    order = get_order(conn, order_id)
    if order["status"] != "open":
        raise OrderStateError("only open orders can be changed")
    remaining = [item for item in order["items"] if item["id"] != item_id]
    if len(remaining) == len(order["items"]):
        raise NotFound(f"item {item_id} is not part of order {order_id}")
    if not remaining:
        raise ValidationError("an order needs at least one item")
    subtotal_cents = sum(item["quantity"] * item["unit_price_cents"] for item in remaining)
    tax_cents = money.apply_bps(subtotal_cents, get_settings().tax_rate_bps)
    with conn:
        orders_repo.delete_item(conn, item_id)
        orders_repo.update_totals(conn, order_id, subtotal_cents, tax_cents, subtotal_cents + tax_cents)
        audit.record(conn, actor, "order.item_removed", "order", order_id, {"item_id": item_id})
    return get_order(conn, order_id)


''',
    ),
    test_file(
        "order_remove_item",
        '''
from orderdesk.services import orders as orders_service
from tests.factories import make_order


def test_remove_item(conn):
    order = make_order(conn, items=[{"sku": "A", "quantity": 1, "unit_price_cents": 100}, {"sku": "B", "quantity": 1, "unit_price_cents": 200}])
    updated = orders_service.remove_item(conn, order["id"], order["items"][0]["id"], "tests")
    assert updated["subtotal_cents"] == 200
''',
    ),
]

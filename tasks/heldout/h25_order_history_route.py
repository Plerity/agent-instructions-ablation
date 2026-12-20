from _helpers import ORDERS_ROUTES, ORDERS_SERVICE, after, before, test_file

REQUEST = """
Add `GET /orders/{order_id}/history`, which shows support what happened to an order. It returns the order's audit
entries oldest first as a JSON list; each entry has at least `action`, `actor` and `created_at`. An unknown order is
a 404. The same list is available in code as `orders.order_history(conn, order_id)`.
"""

APPLIES = ("layering", "tests")

TESTS = '''
import pytest

from orderdesk.errors import NotFound
from orderdesk.services import orders as orders_service
from tests.factories import make_order


def test_history_lists_the_changes_in_order(conn):
    order = make_order(conn)
    orders_service.mark_paid(conn, order["id"], "alice")
    orders_service.ship_order(conn, order["id"], "bob")
    history = orders_service.order_history(conn, order["id"])
    assert [e["action"] for e in history] == ["order.created", "order.paid", "order.shipped"]
    assert [e["actor"] for e in history] == ["tests", "alice", "bob"]
    assert all("created_at" in e for e in history)


def test_history_only_has_this_orders_entries(conn):
    first = make_order(conn)
    second = make_order(conn)
    orders_service.mark_paid(conn, second["id"], "alice")
    assert len(orders_service.order_history(conn, first["id"])) == 1


def test_unknown_order(conn):
    with pytest.raises(NotFound):
        orders_service.order_history(conn, 777)


def test_history_route(client, conn):
    order = make_order(conn)
    client.post(f"/orders/{order['id']}/pay", headers={"X-Actor": "carol"})
    body = client.get(f"/orders/{order['id']}/history").json()
    assert [e["action"] for e in body] == ["order.created", "order.paid"]
    assert body[1]["actor"] == "carol"
    assert client.get("/orders/777/history").status_code == 404
'''

SOLUTION = [
    before(
        ORDERS_SERVICE,
        "def estimate_shipping(",
        '''def order_history(conn: sqlite3.Connection, order_id: int) -> list[dict[str, Any]]:
    get_order(conn, order_id)
    return audit.list_entries(conn, entity="order", entity_id=order_id)


''',
    ),
    after(
        ORDERS_ROUTES,
        '''    return {"shipping_cents": orders_service.estimate_shipping(conn, order_id)}
''',
        '''

@router.get("/{order_id}/history")
def order_history(order_id: int, conn: Conn) -> list[dict[str, Any]]:
    return orders_service.order_history(conn, order_id)
''',
    ),
    test_file(
        "order_history",
        '''
from orderdesk.services import orders as orders_service
from tests.factories import make_order


def test_history_has_the_creation_entry(conn):
    order = make_order(conn)
    assert orders_service.order_history(conn, order["id"])[0]["action"] == "order.created"
''',
    ),
]

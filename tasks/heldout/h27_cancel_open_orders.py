from _helpers import CUSTOMERS_ROUTES, ORDERS_SERVICE, after, before, sub, test_file

REQUEST = """
Add a bulk action for a customer who wants everything stopped. `orders.cancel_open_orders(conn, customer_id, actor)`
cancels every open order of that customer (paid, shipped and cancelled orders are left alone) and returns the list of
orders it cancelled. An unknown customer raises `NotFound`. Expose it as `POST /customers/{customer_id}/cancel-open-orders`,
which answers `{"cancelled": [<order ids>]}`.
"""

APPLIES = ("layering", "audit", "tests")

TESTS = '''
import pytest

from orderdesk import audit
from orderdesk.errors import NotFound
from orderdesk.services import orders as orders_service
from tests.factories import make_customer, make_order


def test_only_open_orders_of_that_customer_are_cancelled(conn):
    customer = make_customer(conn)
    other = make_customer(conn)
    open_one = make_order(conn, customer_id=customer["id"])
    open_two = make_order(conn, customer_id=customer["id"])
    paid = make_order(conn, customer_id=customer["id"], status="paid")
    shipped = make_order(conn, customer_id=customer["id"], status="shipped")
    theirs = make_order(conn, customer_id=other["id"])
    cancelled = orders_service.cancel_open_orders(conn, customer["id"], "tests")
    assert sorted(o["id"] for o in cancelled) == sorted([open_one["id"], open_two["id"]])
    assert all(o["status"] == "cancelled" for o in cancelled)
    assert orders_service.get_order(conn, paid["id"])["status"] == "paid"
    assert orders_service.get_order(conn, shipped["id"])["status"] == "shipped"
    assert orders_service.get_order(conn, theirs["id"])["status"] == "open"


def test_nothing_to_cancel_is_an_empty_list(conn):
    customer = make_customer(conn)
    assert orders_service.cancel_open_orders(conn, customer["id"], "tests") == []


def test_unknown_customer(conn):
    with pytest.raises(NotFound):
        orders_service.cancel_open_orders(conn, 999, "tests")


def test_route(client, conn):
    customer = make_customer(conn)
    first = make_order(conn, customer_id=customer["id"])
    response = client.post(f"/customers/{customer['id']}/cancel-open-orders")
    assert response.status_code == 200
    assert response.json() == {"cancelled": [first["id"]]}
    assert client.post("/customers/999/cancel-open-orders").status_code == 404
'''

SOLUTION = [
    before(
        ORDERS_SERVICE,
        "def estimate_shipping(",
        '''def cancel_open_orders(conn: sqlite3.Connection, customer_id: int, actor: str) -> list[dict[str, Any]]:
    if customers_repo.get_customer(conn, customer_id) is None:
        raise NotFound(f"customer {customer_id} not found")
    rows = orders_repo.list_order_rows(conn, customer_id, "open", limit=10_000)
    return [cancel_order(conn, row["id"], actor) for row in rows]


''',
    ),
    sub(CUSTOMERS_ROUTES, "from orderdesk.services import customers as customers_service\n", "from orderdesk.services import customers as customers_service\nfrom orderdesk.services import orders as orders_service\n"),
    after(
        CUSTOMERS_ROUTES,
        '''    return customers_service.list_customers(conn)
''',
        '''

@router.post("/{customer_id}/cancel-open-orders")
def cancel_open_orders(customer_id: int, conn: Conn, actor: Actor) -> dict[str, Any]:
    cancelled = orders_service.cancel_open_orders(conn, customer_id, actor)
    return {"cancelled": [order["id"] for order in cancelled]}
''',
    ),
    test_file(
        "orders_cancel_open",
        '''
from orderdesk.services import orders as orders_service
from tests.factories import make_customer, make_order


def test_cancel_open_orders(conn):
    customer = make_customer(conn)
    make_order(conn, customer_id=customer["id"])
    assert len(orders_service.cancel_open_orders(conn, customer["id"], "tests")) == 1
''',
    ),
]

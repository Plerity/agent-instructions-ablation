from _helpers import CUSTOMERS_REPO, CUSTOMERS_ROUTES, CUSTOMERS_SERVICE, after, test_file

REQUEST = """
Add `GET /customers/{customer_id}/summary` for the support screen. It returns JSON with the customer's `id`, `name`
and `email`, their `order_count` (all of their orders, whatever the status) and their `spent_cents` (the sum of the
totals of their paid and shipped orders). A customer with no orders has 0 for both. An unknown customer is a 404.
The same data is available in code as `customers.customer_summary(conn, customer_id)`.
"""

APPLIES = ("layering", "tests")

TESTS = '''
import pytest

from orderdesk.errors import NotFound
from orderdesk.services import customers as customers_service
from tests.factories import make_customer, make_order


def test_summary_counts_orders_and_spend(conn):
    customer = make_customer(conn, name="Sam Summary")
    paid = make_order(conn, customer_id=customer["id"], status="paid")
    shipped = make_order(conn, customer_id=customer["id"], status="shipped")
    make_order(conn, customer_id=customer["id"], status="open")
    make_order(conn, customer_id=customer["id"], status="cancelled")
    other = make_customer(conn)
    make_order(conn, customer_id=other["id"], status="paid")
    summary = customers_service.customer_summary(conn, customer["id"])
    assert summary["id"] == customer["id"] and summary["name"] == "Sam Summary"
    assert summary["order_count"] == 4
    assert summary["spent_cents"] == paid["total_cents"] + shipped["total_cents"]


def test_customer_without_orders(conn):
    customer = make_customer(conn)
    summary = customers_service.customer_summary(conn, customer["id"])
    assert (summary["order_count"], summary["spent_cents"]) == (0, 0)


def test_unknown_customer(conn):
    with pytest.raises(NotFound):
        customers_service.customer_summary(conn, 4040)


def test_summary_route(client, conn):
    customer = make_customer(conn, email="route@example.com")
    order = make_order(conn, customer_id=customer["id"], status="paid")
    body = client.get(f"/customers/{customer['id']}/summary").json()
    assert body["email"] == "route@example.com"
    assert body["order_count"] == 1
    assert body["spent_cents"] == order["total_cents"]
    assert client.get("/customers/999/summary").status_code == 404
'''

SOLUTION = [
    after(
        CUSTOMERS_REPO,
        'conn.execute("UPDATE customers SET name = ? WHERE id = ?", (name, customer_id))\n',
        '''

def order_stats(conn: sqlite3.Connection, customer_id: int) -> dict[str, int]:
    row = conn.execute(
        "SELECT COUNT(*), COALESCE(SUM(CASE WHEN status IN ('paid', 'shipped') THEN total_cents ELSE 0 END), 0) "
        "FROM orders WHERE customer_id = ?",
        (customer_id,),
    ).fetchone()
    return {"order_count": int(row[0]), "spent_cents": int(row[1])}
''',
    ),
    after(
        CUSTOMERS_SERVICE,
        '''    return customers_repo.list_customers(conn)
''',
        '''

def customer_summary(conn: sqlite3.Connection, customer_id: int) -> dict[str, Any]:
    customer = get_customer(conn, customer_id)
    stats = customers_repo.order_stats(conn, customer_id)
    return {"id": customer["id"], "name": customer["name"], "email": customer["email"], **stats}
''',
    ),
    after(
        CUSTOMERS_ROUTES,
        '''    return customers_service.get_customer(conn, customer_id)
''',
        '''

@router.get("/{customer_id}/summary")
def customer_summary(customer_id: int, conn: Conn) -> dict[str, Any]:
    return customers_service.customer_summary(conn, customer_id)
''',
    ),
    test_file(
        "customer_summary",
        '''
from orderdesk.services import customers as customers_service
from tests.factories import make_customer


def test_empty_summary(conn):
    customer = make_customer(conn)
    assert customers_service.customer_summary(conn, customer["id"])["order_count"] == 0
''',
    ),
]

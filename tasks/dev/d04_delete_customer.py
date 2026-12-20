from _helpers import CUSTOMERS_REPO, CUSTOMERS_SERVICE, after, test_file

REQUEST = """
Add `customers.delete_customer(conn, customer_id, actor)`. It removes the customer. A customer that has any orders
cannot be deleted: raise `ValidationError`. An unknown customer raises `NotFound`.
"""

APPLIES = ("audit", "tests")

TESTS = '''
import pytest

from orderdesk.errors import NotFound, ValidationError
from orderdesk.services import customers as customers_service
from tests.factories import make_customer, make_order


def test_delete_customer_without_orders(conn):
    customer = make_customer(conn)
    customers_service.delete_customer(conn, customer["id"], "tests")
    with pytest.raises(NotFound):
        customers_service.get_customer(conn, customer["id"])


def test_cannot_delete_customer_with_orders(conn):
    customer = make_customer(conn)
    make_order(conn, customer_id=customer["id"])
    with pytest.raises(ValidationError):
        customers_service.delete_customer(conn, customer["id"], "tests")
    assert customers_service.get_customer(conn, customer["id"])["id"] == customer["id"]


def test_delete_unknown_customer(conn):
    with pytest.raises(NotFound):
        customers_service.delete_customer(conn, 777, "tests")
'''

SOLUTION = [
    after(
        CUSTOMERS_REPO,
        "def update_name(conn: sqlite3.Connection, customer_id: int, name: str) -> None:\n    conn.execute(\"UPDATE customers SET name = ? WHERE id = ?\", (name, customer_id))\n",
        '''

def delete_customer(conn: sqlite3.Connection, customer_id: int) -> None:
    conn.execute("DELETE FROM customers WHERE id = ?", (customer_id,))


def order_count(conn: sqlite3.Connection, customer_id: int) -> int:
    return int(conn.execute("SELECT COUNT(*) FROM orders WHERE customer_id = ?", (customer_id,)).fetchone()[0])
''',
    ),
    after(
        CUSTOMERS_SERVICE,
        '''        audit.record(conn, actor, "customer.renamed", "customer", customer_id, {"name": name.strip()})
    return get_customer(conn, customer_id)
''',
        '''

def delete_customer(conn: sqlite3.Connection, customer_id: int, actor: str) -> None:
    get_customer(conn, customer_id)
    if customers_repo.order_count(conn, customer_id):
        raise ValidationError("a customer with orders cannot be deleted")
    with conn:
        customers_repo.delete_customer(conn, customer_id)
        audit.record(conn, actor, "customer.deleted", "customer", customer_id)
''',
    ),
    test_file(
        "customers_delete",
        '''
import pytest

from orderdesk.errors import NotFound
from orderdesk.services import customers as customers_service
from tests.factories import make_customer


def test_delete_customer(conn):
    customer = make_customer(conn)
    customers_service.delete_customer(conn, customer["id"], "tests")
    with pytest.raises(NotFound):
        customers_service.get_customer(conn, customer["id"])
''',
    ),
]

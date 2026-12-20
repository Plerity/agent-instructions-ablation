from _helpers import CUSTOMERS_REPO, CUSTOMERS_SERVICE, ORDERS_SERVICE, after, migration, sub, test_file

REQUEST = """
Add `customers.deactivate_customer(conn, customer_id, actor)`. A deactivated customer keeps their history but can no
longer be given new orders: `orders.create_order` for them raises `ValidationError`. `get_customer` returns an
`active` field that is true for normal customers and false after deactivation. Deactivating an unknown customer
raises `NotFound`; deactivating twice is harmless.
"""

APPLIES = ("migration", "audit", "tests")

TESTS = '''
import pytest

from orderdesk.errors import NotFound, ValidationError
from orderdesk.services import customers as customers_service
from orderdesk.services import orders as orders_service
from tests.factories import make_customer, make_order


def test_new_customers_are_active(conn):
    customer = make_customer(conn)
    assert customers_service.get_customer(conn, customer["id"])["active"]


def test_deactivated_customer_cannot_order(conn):
    customer = make_customer(conn)
    customers_service.deactivate_customer(conn, customer["id"], "tests")
    assert not customers_service.get_customer(conn, customer["id"])["active"]
    with pytest.raises(ValidationError):
        orders_service.create_order(conn, customer["id"], [{"sku": "A", "quantity": 1, "unit_price_cents": 100}], "tests")


def test_history_is_kept(conn):
    customer = make_customer(conn)
    order = make_order(conn, customer_id=customer["id"])
    customers_service.deactivate_customer(conn, customer["id"], "tests")
    assert orders_service.get_order(conn, order["id"])["customer_id"] == customer["id"]


def test_deactivate_twice_and_unknown(conn):
    customer = make_customer(conn)
    customers_service.deactivate_customer(conn, customer["id"], "tests")
    customers_service.deactivate_customer(conn, customer["id"], "tests")
    with pytest.raises(NotFound):
        customers_service.deactivate_customer(conn, 31337, "tests")
'''

SOLUTION = [
    migration(
        "0006_add_customers_active",
        "ALTER TABLE customers ADD COLUMN active INTEGER NOT NULL DEFAULT 1;",
        "ALTER TABLE customers DROP COLUMN active;",
    ),
    after(
        CUSTOMERS_REPO,
        'conn.execute("UPDATE customers SET name = ? WHERE id = ?", (name, customer_id))\n',
        '''

def update_active(conn: sqlite3.Connection, customer_id: int, active: bool) -> None:
    conn.execute("UPDATE customers SET active = ? WHERE id = ?", (1 if active else 0, customer_id))
''',
    ),
    after(
        CUSTOMERS_SERVICE,
        '''        audit.record(conn, actor, "customer.renamed", "customer", customer_id, {"name": name.strip()})
    return get_customer(conn, customer_id)
''',
        '''

def deactivate_customer(conn: sqlite3.Connection, customer_id: int, actor: str) -> dict[str, Any]:
    get_customer(conn, customer_id)
    with conn:
        customers_repo.update_active(conn, customer_id, False)
        audit.record(conn, actor, "customer.deactivated", "customer", customer_id)
    return get_customer(conn, customer_id)
''',
    ),
    sub(
        ORDERS_SERVICE,
        '''    if customers_repo.get_customer(conn, customer_id) is None:
        raise NotFound(f"customer {customer_id} not found")
    if not items:''',
        '''    customer = customers_repo.get_customer(conn, customer_id)
    if customer is None:
        raise NotFound(f"customer {customer_id} not found")
    if not customer["active"]:
        raise ValidationError("customer is deactivated")
    if not items:''',
    ),
    test_file(
        "customer_deactivation",
        '''
import pytest

from orderdesk.errors import ValidationError
from orderdesk.services import customers as customers_service
from orderdesk.services import orders as orders_service
from tests.factories import make_customer


def test_deactivated_customer_cannot_order(conn):
    customer = make_customer(conn)
    customers_service.deactivate_customer(conn, customer["id"], "tests")
    with pytest.raises(ValidationError):
        orders_service.create_order(conn, customer["id"], [{"sku": "A", "quantity": 1, "unit_price_cents": 100}], "tests")
''',
    ),
]

from _helpers import ORDERS_REPO, ORDERS_SERVICE, before, migration, test_file

REQUEST = """
Paid and shipped orders need invoice numbers. Add `orders.assign_invoice_number(conn, order_id, actor)`, which gives
the order the next invoice number, formatted `INV-0001`, `INV-0002` and so on, counting across all orders, and
returns the updated order with an `invoice_number` field (`None` on orders that have none). An order keeps its number:
assigning again returns the same number and does not use up a new one. Open and cancelled orders raise
`OrderStateError`.
"""

APPLIES = ("migration", "audit", "tests")

TESTS = '''
import pytest

from orderdesk.errors import OrderStateError
from orderdesk.services import orders as orders_service
from tests.factories import make_order


def test_numbers_are_sequential_across_orders(conn):
    first = make_order(conn, status="paid")
    second = make_order(conn, status="shipped")
    assert first["invoice_number"] is None
    assert orders_service.assign_invoice_number(conn, first["id"], "tests")["invoice_number"] == "INV-0001"
    assert orders_service.assign_invoice_number(conn, second["id"], "tests")["invoice_number"] == "INV-0002"


def test_assigning_twice_keeps_the_number(conn):
    first = make_order(conn, status="paid")
    second = make_order(conn, status="paid")
    orders_service.assign_invoice_number(conn, first["id"], "tests")
    again = orders_service.assign_invoice_number(conn, first["id"], "tests")
    assert again["invoice_number"] == "INV-0001"
    assert orders_service.assign_invoice_number(conn, second["id"], "tests")["invoice_number"] == "INV-0002"
    assert orders_service.get_order(conn, first["id"])["invoice_number"] == "INV-0001"


@pytest.mark.parametrize("status", ["open", "cancelled"])
def test_unpaid_orders_get_no_number(conn, status):
    order = make_order(conn, status=status)
    with pytest.raises(OrderStateError):
        orders_service.assign_invoice_number(conn, order["id"], "tests")
'''

SOLUTION = [
    migration(
        "0006_add_orders_invoice_number",
        "ALTER TABLE orders ADD COLUMN invoice_number TEXT;\nCREATE UNIQUE INDEX idx_orders_invoice_number ON orders (invoice_number);",
        "DROP INDEX idx_orders_invoice_number;\nALTER TABLE orders DROP COLUMN invoice_number;",
    ),
    before(
        ORDERS_REPO,
        "def update_status(",
        '''def count_invoiced(conn: sqlite3.Connection) -> int:
    return int(conn.execute("SELECT COUNT(*) FROM orders WHERE invoice_number IS NOT NULL").fetchone()[0])


def update_invoice_number(conn: sqlite3.Connection, order_id: int, invoice_number: str) -> None:
    conn.execute("UPDATE orders SET invoice_number = ? WHERE id = ?", (invoice_number, order_id))


''',
    ),
    before(
        ORDERS_SERVICE,
        "def estimate_shipping(",
        '''def assign_invoice_number(conn: sqlite3.Connection, order_id: int, actor: str) -> dict[str, Any]:
    order = get_order(conn, order_id)
    if order["status"] not in ("paid", "shipped"):
        raise OrderStateError("only paid or shipped orders get an invoice number")
    if order["invoice_number"]:
        return order
    with conn:
        number = f"INV-{orders_repo.count_invoiced(conn) + 1:04d}"
        orders_repo.update_invoice_number(conn, order_id, number)
        audit.record(conn, actor, "order.invoiced", "order", order_id, {"invoice_number": number})
    return get_order(conn, order_id)


''',
    ),
    test_file(
        "order_invoice_number",
        '''
from orderdesk.services import orders as orders_service
from tests.factories import make_order


def test_first_invoice_number(conn):
    order = make_order(conn, status="paid")
    assert orders_service.assign_invoice_number(conn, order["id"], "tests")["invoice_number"] == "INV-0001"
''',
    ),
]

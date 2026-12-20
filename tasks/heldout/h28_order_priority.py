from _helpers import ORDERS_REPO, ORDERS_SERVICE, before, migration, test_file

REQUEST = """
Orders can be flagged for rush handling. Add `orders.set_priority(conn, order_id, priority, actor)` where `priority`
is `"normal"` or `"rush"` (anything else raises `ValidationError`). `get_order` returns the order's `priority`, which
is `"normal"` for every order until it is changed. Only open and paid orders can change priority; shipped and
cancelled orders raise `OrderStateError`. Return the updated order.
"""

APPLIES = ("migration", "audit", "tests")

TESTS = '''
import pytest

from orderdesk.errors import OrderStateError, ValidationError
from orderdesk.services import orders as orders_service
from tests.factories import make_order


def test_priority_defaults_to_normal(conn):
    assert make_order(conn)["priority"] == "normal"


def test_set_priority_is_stored(conn):
    order = make_order(conn)
    assert orders_service.set_priority(conn, order["id"], "rush", "tests")["priority"] == "rush"
    assert orders_service.get_order(conn, order["id"])["priority"] == "rush"
    assert orders_service.set_priority(conn, order["id"], "normal", "tests")["priority"] == "normal"


def test_paid_orders_can_change(conn):
    order = make_order(conn, status="paid")
    assert orders_service.set_priority(conn, order["id"], "rush", "tests")["priority"] == "rush"


def test_unknown_priority(conn):
    order = make_order(conn)
    with pytest.raises(ValidationError):
        orders_service.set_priority(conn, order["id"], "urgent", "tests")


@pytest.mark.parametrize("status", ["shipped", "cancelled"])
def test_finished_orders_cannot_change(conn, status):
    order = make_order(conn, status=status)
    with pytest.raises(OrderStateError):
        orders_service.set_priority(conn, order["id"], "rush", "tests")
'''

SOLUTION = [
    migration(
        "0006_add_orders_priority",
        "ALTER TABLE orders ADD COLUMN priority TEXT NOT NULL DEFAULT 'normal';",
        "ALTER TABLE orders DROP COLUMN priority;",
    ),
    before(
        ORDERS_REPO,
        "def update_status(",
        '''def update_priority(conn: sqlite3.Connection, order_id: int, priority: str) -> None:
    conn.execute("UPDATE orders SET priority = ?, updated_at = datetime('now') WHERE id = ?", (priority, order_id))


''',
    ),
    before(
        ORDERS_SERVICE,
        "def estimate_shipping(",
        '''def set_priority(conn: sqlite3.Connection, order_id: int, priority: str, actor: str) -> dict[str, Any]:
    if priority not in ("normal", "rush"):
        raise ValidationError("priority must be normal or rush")
    order = get_order(conn, order_id)
    if order["status"] not in ("open", "paid"):
        raise OrderStateError("only open or paid orders can change priority")
    with conn:
        orders_repo.update_priority(conn, order_id, priority)
        audit.record(conn, actor, "order.priority_set", "order", order_id, {"priority": priority})
    return get_order(conn, order_id)


''',
    ),
    test_file(
        "order_priority",
        '''
from orderdesk.services import orders as orders_service
from tests.factories import make_order


def test_set_priority(conn):
    order = make_order(conn)
    assert orders_service.set_priority(conn, order["id"], "rush", "tests")["priority"] == "rush"
''',
    ),
]

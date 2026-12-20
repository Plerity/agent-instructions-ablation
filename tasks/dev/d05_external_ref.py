from _helpers import ORDERS_REPO, ORDERS_SERVICE, after, before, migration, test_file

REQUEST = """
Orders need an external reference from the shop front end. Add `orders.set_external_ref(conn, order_id, ref, actor)`
which stores a reference string on the order and returns the updated order. References are unique across orders:
setting a reference that another order already has raises `ValidationError`. `orders.find_by_external_ref(conn, ref)`
returns the order with that reference, or raises `NotFound`.
"""

APPLIES = ("migration", "audit", "tests")

TESTS = '''
import pytest

from orderdesk.errors import NotFound, ValidationError
from orderdesk.services import orders as orders_service
from tests.factories import make_order


def test_set_and_find_by_reference(conn):
    order = make_order(conn)
    orders_service.set_external_ref(conn, order["id"], "WEB-1001", "tests")
    assert orders_service.find_by_external_ref(conn, "WEB-1001")["id"] == order["id"]


def test_reference_is_unique(conn):
    first = make_order(conn)
    second = make_order(conn)
    orders_service.set_external_ref(conn, first["id"], "WEB-1", "tests")
    with pytest.raises(ValidationError):
        orders_service.set_external_ref(conn, second["id"], "WEB-1", "tests")


def test_unknown_reference(conn):
    with pytest.raises(NotFound):
        orders_service.find_by_external_ref(conn, "nope")
'''

SOLUTION = [
    migration(
        "0006_add_orders_external_ref",
        "ALTER TABLE orders ADD COLUMN external_ref TEXT;\nCREATE UNIQUE INDEX idx_orders_external_ref ON orders (external_ref);",
        "DROP INDEX idx_orders_external_ref;\nALTER TABLE orders DROP COLUMN external_ref;",
    ),
    before(
        ORDERS_REPO,
        "def update_status(",
        '''def update_external_ref(conn: sqlite3.Connection, order_id: int, ref: str) -> None:
    conn.execute("UPDATE orders SET external_ref = ? WHERE id = ?", (ref, order_id))


def find_by_external_ref(conn: sqlite3.Connection, ref: str) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM orders WHERE external_ref = ?", (ref,)).fetchone()
    return dict(row) if row else None


''',
    ),
    before(
        ORDERS_SERVICE,
        "def estimate_shipping(",
        '''def set_external_ref(conn: sqlite3.Connection, order_id: int, ref: str, actor: str) -> dict[str, Any]:
    get_order(conn, order_id)
    existing = orders_repo.find_by_external_ref(conn, ref)
    if existing is not None and existing["id"] != order_id:
        raise ValidationError("reference already used by another order")
    with conn:
        orders_repo.update_external_ref(conn, order_id, ref)
        audit.record(conn, actor, "order.external_ref_set", "order", order_id, {"ref": ref})
    return get_order(conn, order_id)


def find_by_external_ref(conn: sqlite3.Connection, ref: str) -> dict[str, Any]:
    order = orders_repo.find_by_external_ref(conn, ref)
    if order is None:
        raise NotFound(f"no order with reference {ref}")
    return get_order(conn, order["id"])


''',
    ),
    test_file(
        "order_external_ref",
        '''
from orderdesk.services import orders as orders_service
from tests.factories import make_order


def test_external_ref_roundtrip(conn):
    order = make_order(conn)
    orders_service.set_external_ref(conn, order["id"], "WEB-7", "tests")
    assert orders_service.find_by_external_ref(conn, "WEB-7")["id"] == order["id"]
''',
    ),
]

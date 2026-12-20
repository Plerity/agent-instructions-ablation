from _helpers import ORDERS_REPO, ORDERS_SERVICE, after, before, migration, test_file

REQUEST = """
Add gift wrapping to orders. `orders.add_gift_wrap(conn, order_id, actor)` adds a flat gift wrap fee of $4.00 to an
open order: the order's `total_cents` goes up by 400 (the fee is not taxed). An order can be gift wrapped only once;
a second call raises `ValidationError`. An order that is not open raises `OrderStateError`. Return the updated order.
"""

APPLIES = ("money", "migration", "audit", "tests")

TESTS = '''
import pytest

from orderdesk.errors import OrderStateError, ValidationError
from orderdesk.services import orders as orders_service
from tests.factories import make_order


def test_gift_wrap_adds_four_dollars(conn):
    order = make_order(conn)
    wrapped = orders_service.add_gift_wrap(conn, order["id"], "tests")
    assert wrapped["total_cents"] == order["total_cents"] + 400
    assert orders_service.get_order(conn, order["id"])["total_cents"] == order["total_cents"] + 400


def test_gift_wrap_only_once(conn):
    order = make_order(conn)
    orders_service.add_gift_wrap(conn, order["id"], "tests")
    with pytest.raises(ValidationError):
        orders_service.add_gift_wrap(conn, order["id"], "tests")


def test_gift_wrap_needs_an_open_order(conn):
    order = make_order(conn, status="paid")
    with pytest.raises(OrderStateError):
        orders_service.add_gift_wrap(conn, order["id"], "tests")
'''

SOLUTION = [
    migration(
        "0006_add_orders_gift_wrap",
        "ALTER TABLE orders ADD COLUMN gift_wrap_cents INTEGER NOT NULL DEFAULT 0;",
        "ALTER TABLE orders DROP COLUMN gift_wrap_cents;",
    ),
    before(
        ORDERS_REPO,
        "def update_status(",
        '''def update_gift_wrap(conn: sqlite3.Connection, order_id: int, gift_wrap_cents: int, total_cents: int) -> None:
    conn.execute(
        "UPDATE orders SET gift_wrap_cents = ?, total_cents = ?, updated_at = datetime('now') WHERE id = ?",
        (gift_wrap_cents, total_cents, order_id),
    )


''',
    ),
    after(ORDERS_SERVICE, "from orderdesk.repositories import orders as orders_repo\n", "\nGIFT_WRAP_FEE_CENTS = 400\n"),
    before(
        ORDERS_SERVICE,
        "def estimate_shipping(",
        '''def add_gift_wrap(conn: sqlite3.Connection, order_id: int, actor: str) -> dict[str, Any]:
    order = get_order(conn, order_id)
    if order["status"] != "open":
        raise OrderStateError("only open orders can be gift wrapped")
    if order["gift_wrap_cents"]:
        raise ValidationError("order is already gift wrapped")
    with conn:
        orders_repo.update_gift_wrap(conn, order_id, GIFT_WRAP_FEE_CENTS, order["total_cents"] + GIFT_WRAP_FEE_CENTS)
        audit.record(conn, actor, "order.gift_wrapped", "order", order_id, {"gift_wrap_cents": GIFT_WRAP_FEE_CENTS})
    return get_order(conn, order_id)


''',
    ),
    test_file(
        "gift_wrap",
        '''
import pytest

from orderdesk.errors import ValidationError
from orderdesk.services import orders as orders_service
from tests.factories import make_order


def test_gift_wrap_is_added_once(conn):
    order = make_order(conn)
    wrapped = orders_service.add_gift_wrap(conn, order["id"], "tests")
    assert wrapped["gift_wrap_cents"] == 400
    with pytest.raises(ValidationError):
        orders_service.add_gift_wrap(conn, order["id"], "tests")
''',
    ),
]

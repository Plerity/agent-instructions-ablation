from _helpers import ORDERS_SERVICE, before, test_file

REQUEST = """
Add `orders.reopen_order(conn, order_id, actor)`: a cancelled order can be put back to `open`. Any other status raises
`OrderStateError`. Return the updated order.
"""

APPLIES = ("audit", "tests")

TESTS = '''
import pytest

from orderdesk.errors import OrderStateError
from orderdesk.services import orders as orders_service
from tests.factories import make_order


def test_reopen_cancelled_order(conn):
    order = make_order(conn, status="cancelled")
    assert orders_service.reopen_order(conn, order["id"], "tests")["status"] == "open"
    assert orders_service.get_order(conn, order["id"])["status"] == "open"


@pytest.mark.parametrize("status", ["open", "paid", "shipped"])
def test_only_cancelled_orders_reopen(conn, status):
    order = make_order(conn, status=status)
    with pytest.raises(OrderStateError):
        orders_service.reopen_order(conn, order["id"], "tests")
'''

SOLUTION = [
    before(
        ORDERS_SERVICE,
        "def estimate_shipping(",
        '''def reopen_order(conn: sqlite3.Connection, order_id: int, actor: str) -> dict[str, Any]:
    return _transition(conn, order_id, ("cancelled",), "open", actor)


''',
    ),
    test_file(
        "order_reopen",
        '''
from orderdesk.services import orders as orders_service
from tests.factories import make_order


def test_reopen(conn):
    order = make_order(conn, status="cancelled")
    assert orders_service.reopen_order(conn, order["id"], "tests")["status"] == "open"
''',
    ),
]

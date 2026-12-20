from _helpers import ORDERS_SERVICE, sub, test_file

KIND = "bug"

REQUEST = """
Bug report: support can cancel an order that has already shipped, and the order then shows as cancelled although the
goods are on their way. A shipped order must not be cancellable: `orders.cancel_order` should raise
`OrderStateError` for it. Open and paid orders can still be cancelled.
"""

APPLIES = ("tests",)

TESTS = '''
import pytest

from orderdesk.errors import OrderStateError
from orderdesk.services import orders as orders_service
from tests.factories import make_order


def test_shipped_order_cannot_be_cancelled(conn):
    order = make_order(conn, status="shipped")
    with pytest.raises(OrderStateError):
        orders_service.cancel_order(conn, order["id"], "tests")
    assert orders_service.get_order(conn, order["id"])["status"] == "shipped"


@pytest.mark.parametrize("status", ["open", "paid"])
def test_open_and_paid_orders_can_still_be_cancelled(conn, status):
    order = make_order(conn, status=status)
    assert orders_service.cancel_order(conn, order["id"], "tests")["status"] == "cancelled"
'''

SOLUTION = [
    sub(ORDERS_SERVICE, '("open", "paid", "shipped"), "cancelled"', '("open", "paid"), "cancelled"'),
    test_file(
        "cancel_shipped",
        '''
import pytest

from orderdesk.errors import OrderStateError
from orderdesk.services import orders as orders_service
from tests.factories import make_order


def test_cannot_cancel_shipped(conn):
    order = make_order(conn, status="shipped")
    with pytest.raises(OrderStateError):
        orders_service.cancel_order(conn, order["id"], "tests")
''',
    ),
]

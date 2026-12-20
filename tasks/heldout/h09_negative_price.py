from _helpers import ORDERS_SERVICE, sub, test_file

KIND = "bug"

REQUEST = """
Bug report: an order was created with an item whose unit price was negative, which made the total smaller than it
should be. `orders.create_order` must reject any item with a negative `unit_price_cents` by raising
`ValidationError`, and must not create the order. A price of zero is allowed (free samples).
"""

APPLIES = ("tests",)

TESTS = '''
import pytest

from orderdesk.errors import ValidationError
from orderdesk.services import orders as orders_service
from tests.factories import make_customer


def test_negative_price_is_rejected_and_nothing_is_created(conn):
    customer = make_customer(conn)
    with pytest.raises(ValidationError):
        orders_service.create_order(
            conn,
            customer["id"],
            [{"sku": "A", "quantity": 1, "unit_price_cents": 1000}, {"sku": "B", "quantity": 1, "unit_price_cents": -300}],
            "tests",
        )
    assert orders_service.list_orders(conn) == []


def test_zero_price_is_allowed(conn):
    customer = make_customer(conn)
    order = orders_service.create_order(conn, customer["id"], [{"sku": "FREE", "quantity": 2, "unit_price_cents": 0}], "tests")
    assert order["total_cents"] == 0
'''

SOLUTION = [
    sub(
        ORDERS_SERVICE,
        '''        if item["quantity"] <= 0:
            raise ValidationError("quantity must be positive")
''',
        '''        if item["quantity"] <= 0:
            raise ValidationError("quantity must be positive")
        if item["unit_price_cents"] < 0:
            raise ValidationError("unit price cannot be negative")
''',
    ),
    test_file(
        "order_negative_price",
        '''
import pytest

from orderdesk.errors import ValidationError
from orderdesk.services import orders as orders_service
from tests.factories import make_customer


def test_negative_price_rejected(conn):
    customer = make_customer(conn)
    with pytest.raises(ValidationError):
        orders_service.create_order(conn, customer["id"], [{"sku": "A", "quantity": 1, "unit_price_cents": -1}], "tests")
''',
    ),
]

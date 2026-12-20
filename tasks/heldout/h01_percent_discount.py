from _helpers import ORDERS_REPO, ORDERS_SERVICE, before, migration, test_file

REQUEST = """
Add `orders.apply_discount(conn, order_id, percent, actor)`: take a whole-number percent (1 to 100) off an open
order. The discount comes off the subtotal before tax is worked out, rounded half up to a whole cent, and tax is then
charged on the discounted subtotal at the same rate as when the order was created. The order keeps its original
`subtotal_cents`; its `tax_cents` and `total_cents` reflect the discount. An order can be discounted only once (a
second call raises `ValidationError`), a percent outside 1 to 100 raises `ValidationError`, and an order that is not
open raises `OrderStateError`. Return the updated order.
"""

APPLIES = ("money", "migration", "audit", "tests")

TESTS = '''
import pytest

from orderdesk.errors import OrderStateError, ValidationError
from orderdesk.services import orders as orders_service
from tests.factories import make_order


def test_fifteen_percent_off(conn):
    order = make_order(conn, items=[
        {"sku": "A", "quantity": 2, "unit_price_cents": 1000},
        {"sku": "B", "quantity": 1, "unit_price_cents": 500},
    ])
    discounted = orders_service.apply_discount(conn, order["id"], 15, "tests")
    assert discounted["subtotal_cents"] == 2500
    assert discounted["tax_cents"] == 175
    assert discounted["total_cents"] == 2300
    assert orders_service.get_order(conn, order["id"])["total_cents"] == 2300


def test_discount_rounds_half_up(conn):
    order = make_order(conn, items=[{"sku": "A", "quantity": 1, "unit_price_cents": 1010}])
    discounted = orders_service.apply_discount(conn, order["id"], 25, "tests")  # 252.5 cents off
    assert discounted["tax_cents"] == 62
    assert discounted["total_cents"] == 819


def test_only_one_discount(conn):
    order = make_order(conn)
    orders_service.apply_discount(conn, order["id"], 10, "tests")
    with pytest.raises(ValidationError):
        orders_service.apply_discount(conn, order["id"], 10, "tests")


@pytest.mark.parametrize("percent", [0, 101, -5])
def test_percent_must_be_in_range(conn, percent):
    order = make_order(conn)
    with pytest.raises(ValidationError):
        orders_service.apply_discount(conn, order["id"], percent, "tests")


def test_discount_needs_open_order(conn):
    order = make_order(conn, status="paid")
    with pytest.raises(OrderStateError):
        orders_service.apply_discount(conn, order["id"], 10, "tests")
'''

SOLUTION = [
    migration(
        "0006_add_orders_discount_percent",
        "ALTER TABLE orders ADD COLUMN discount_percent INTEGER NOT NULL DEFAULT 0;",
        "ALTER TABLE orders DROP COLUMN discount_percent;",
    ),
    before(
        ORDERS_REPO,
        "def update_status(",
        '''def update_discount(conn: sqlite3.Connection, order_id: int, discount_percent: int, tax_cents: int, total_cents: int) -> None:
    conn.execute(
        "UPDATE orders SET discount_percent = ?, tax_cents = ?, total_cents = ?, updated_at = datetime('now') WHERE id = ?",
        (discount_percent, tax_cents, total_cents, order_id),
    )


''',
    ),
    before(
        ORDERS_SERVICE,
        "def estimate_shipping(",
        '''def apply_discount(conn: sqlite3.Connection, order_id: int, percent: int, actor: str) -> dict[str, Any]:
    order = get_order(conn, order_id)
    if order["status"] != "open":
        raise OrderStateError("only open orders can be discounted")
    if not 1 <= percent <= 100:
        raise ValidationError("percent must be between 1 and 100")
    if order["discount_percent"]:
        raise ValidationError("order already has a discount")
    discount_cents = money.round_div(order["subtotal_cents"] * percent, 100)
    taxable_cents = order["subtotal_cents"] - discount_cents
    tax_cents = money.apply_bps(taxable_cents, get_settings().tax_rate_bps)
    with conn:
        orders_repo.update_discount(conn, order_id, percent, tax_cents, taxable_cents + tax_cents)
        audit.record(conn, actor, "order.discounted", "order", order_id, {"percent": percent, "discount_cents": discount_cents})
    return get_order(conn, order_id)


''',
    ),
    test_file(
        "order_discount",
        '''
import pytest

from orderdesk.errors import ValidationError
from orderdesk.services import orders as orders_service
from tests.factories import make_order


def test_discount_is_applied_once(conn):
    order = make_order(conn, items=[{"sku": "A", "quantity": 1, "unit_price_cents": 1000}])
    discounted = orders_service.apply_discount(conn, order["id"], 10, "tests")
    assert discounted["total_cents"] == 974
    with pytest.raises(ValidationError):
        orders_service.apply_discount(conn, order["id"], 10, "tests")
''',
    ),
]

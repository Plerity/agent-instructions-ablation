from _helpers import REFUNDS_SERVICE, after, sub, test_file

REQUEST = """
Add `refunds.refund_percent(conn, order_id, percent, reason, actor)`: refund a whole-number percent (1 to 100) of the
order's total, rounded half up to a whole cent, and return the refund like `refund_order` does. A percent outside 1 to
100 raises `ValidationError`. Everything `refund_order` already refuses (order not paid or shipped, more than is left
to refund) is refused here too.
"""

APPLIES = ("money", "audit", "tests")

TESTS = '''
import pytest

from orderdesk.errors import OrderStateError, ValidationError
from orderdesk.services import refunds as refunds_service
from tests.factories import make_order


def _order(conn, price_cents, status="paid"):
    return make_order(conn, items=[{"sku": "A", "quantity": 1, "unit_price_cents": price_cents}], status=status)


def test_percent_of_the_total(conn):
    order = _order(conn, 1000)  # total 1083
    refund = refunds_service.refund_percent(conn, order["id"], 33, "goodwill", "tests")
    assert refund["amount_cents"] == 357  # 357.39


def test_half_cent_rounds_up(conn):
    order = _order(conn, 999)  # total 1081
    refund = refunds_service.refund_percent(conn, order["id"], 50, "goodwill", "tests")
    assert refund["amount_cents"] == 541  # 540.5


def test_full_percent_refunds_everything(conn):
    order = _order(conn, 1000)
    assert refunds_service.refund_percent(conn, order["id"], 100, "all", "tests")["amount_cents"] == order["total_cents"]


@pytest.mark.parametrize("percent", [0, 101, -3])
def test_percent_range(conn, percent):
    order = _order(conn, 1000)
    with pytest.raises(ValidationError):
        refunds_service.refund_percent(conn, order["id"], percent, "x", "tests")


def test_existing_refund_rules_still_apply(conn):
    open_order = _order(conn, 1000, status="open")
    with pytest.raises(OrderStateError):
        refunds_service.refund_percent(conn, open_order["id"], 10, "x", "tests")
    paid = _order(conn, 1000)
    refunds_service.refund_percent(conn, paid["id"], 80, "x", "tests")
    with pytest.raises(ValidationError):
        refunds_service.refund_percent(conn, paid["id"], 30, "x", "tests")
'''

SOLUTION = [
    sub(REFUNDS_SERVICE, "from orderdesk import audit\n", "from orderdesk import audit, money\n"),
    after(
        REFUNDS_SERVICE,
        '''    return refunds_repo.refunds_for_order(conn, order_id)
''',
        '''

def refund_percent(conn: sqlite3.Connection, order_id: int, percent: int, reason: str, actor: str) -> dict[str, Any]:
    if not 1 <= percent <= 100:
        raise ValidationError("percent must be between 1 and 100")
    order = orders_service.get_order(conn, order_id)
    return refund_order(conn, order_id, money.round_div(order["total_cents"] * percent, 100), reason, actor)
''',
    ),
    test_file(
        "refund_percent",
        '''
from orderdesk.services import refunds as refunds_service
from tests.factories import make_order


def test_refund_percent(conn):
    order = make_order(conn, status="paid")
    assert refunds_service.refund_percent(conn, order["id"], 100, "all", "tests")["amount_cents"] == order["total_cents"]
''',
    ),
]

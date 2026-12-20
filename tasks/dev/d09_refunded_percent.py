from _helpers import REFUNDS_SERVICE, sub, test_file

REQUEST = """
`refunds.refund_summary(conn, order_id)` should also report `refunded_percent`: the whole percent of the order total
that has been refunded so far, rounded half up (so 2.5 percent shows as 3 and 2.4 as 2). It is 0 when nothing has
been refunded.
"""

APPLIES = ("money", "tests")

TESTS = '''
from orderdesk.services import refunds as refunds_service
from tests.factories import make_order


def _order(conn):
    # one item of 1000 cents: tax 83, total 1083
    return make_order(conn, items=[{"sku": "A", "quantity": 1, "unit_price_cents": 1000}], status="paid")


def test_zero_when_nothing_refunded(conn):
    order = _order(conn)
    assert refunds_service.refund_summary(conn, order["id"])["refunded_percent"] == 0


def test_rounds_half_up(conn):
    order = _order(conn)
    refunds_service.refund_order(conn, order["id"], 27, "x", "tests")  # 27 / 1083 = 2.49 percent
    assert refunds_service.refund_summary(conn, order["id"])["refunded_percent"] == 2
    refunds_service.refund_order(conn, order["id"], 1, "x", "tests")  # 28 / 1083 = 2.585 percent
    assert refunds_service.refund_summary(conn, order["id"])["refunded_percent"] == 3


def test_full_refund_is_one_hundred(conn):
    order = _order(conn)
    refunds_service.refund_order(conn, order["id"], order["total_cents"], "x", "tests")
    assert refunds_service.refund_summary(conn, order["id"])["refunded_percent"] == 100
'''

SOLUTION = [
    sub(REFUNDS_SERVICE, "from orderdesk import audit\n", "from orderdesk import audit, money\n"),
    sub(REFUNDS_SERVICE, "def refund_summary(conn: sqlite3.Connection, order_id: int) -> dict[str, int]:", "def refund_summary(conn: sqlite3.Connection, order_id: int) -> dict[str, int]:\n    \"\"\"Totals for one order; refunded_percent is the whole percent refunded, rounded half up.\"\"\""),
    sub(
        REFUNDS_SERVICE,
        '        "remaining_cents": order["total_cents"] - refunded_cents,\n',
        '        "remaining_cents": order["total_cents"] - refunded_cents,\n        "refunded_percent": money.round_div(refunded_cents * 100, order["total_cents"]),\n',
    ),
    test_file(
        "refund_summary_percent",
        '''
from orderdesk.services import refunds as refunds_service
from tests.factories import make_order


def test_refunded_percent(conn):
    order = make_order(conn, status="paid")
    refunds_service.refund_order(conn, order["id"], order["total_cents"], "full", "tests")
    assert refunds_service.refund_summary(conn, order["id"])["refunded_percent"] == 100
''',
    ),
]

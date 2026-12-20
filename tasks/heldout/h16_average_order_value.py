from _helpers import REPORTS_SERVICE, after, sub, test_file

REQUEST = """
Add `reports.average_order_value_cents(conn)`: the average `total_cents` of all paid and shipped orders, as a whole
number of cents rounded half up (so 1082.5 becomes 1083). With no such orders it returns 0.
"""

APPLIES = ("money", "tests")

TESTS = '''
from orderdesk.services import reports as reports_service
from tests.factories import make_order


def _item(price_cents):
    return [{"sku": "A", "quantity": 1, "unit_price_cents": price_cents}]


def test_no_orders_is_zero(conn):
    assert reports_service.average_order_value_cents(conn) == 0


def test_open_and_cancelled_orders_are_ignored(conn):
    make_order(conn, items=_item(1000), status="paid")
    make_order(conn, items=_item(5000), status="open")
    make_order(conn, items=_item(7000), status="cancelled")
    assert reports_service.average_order_value_cents(conn) == 1083


def test_half_cent_rounds_up(conn):
    make_order(conn, items=_item(999), status="paid")      # total 1081
    make_order(conn, items=_item(1001), status="shipped")  # total 1084
    assert reports_service.average_order_value_cents(conn) == 1083  # 1082.5


def test_exact_average(conn):
    make_order(conn, items=_item(1000), status="paid")
    make_order(conn, items=_item(1000), status="shipped")
    assert reports_service.average_order_value_cents(conn) == 1083
'''

SOLUTION = [
    sub(REPORTS_SERVICE, "from typing import Any\n", "from typing import Any\n\nfrom orderdesk import money\n"),
    after(
        REPORTS_SERVICE,
        "    return [dict(row) for row in rows]\n",
        '''

def average_order_value_cents(conn: sqlite3.Connection) -> int:
    """Average total of paid and shipped orders in whole cents, rounded half up; 0 when there are none."""
    row = conn.execute(
        "SELECT COALESCE(SUM(total_cents), 0), COUNT(*) FROM orders WHERE status IN ('paid', 'shipped')"
    ).fetchone()
    return money.round_div(int(row[0]), int(row[1])) if row[1] else 0
''',
    ),
    test_file(
        "report_average_order_value",
        '''
from orderdesk.services import reports as reports_service
from tests.factories import make_order


def test_average_of_one_order_is_its_total(conn):
    order = make_order(conn, status="paid")
    assert reports_service.average_order_value_cents(conn) == order["total_cents"]
''',
    ),
]

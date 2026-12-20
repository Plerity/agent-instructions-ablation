from _helpers import REPORTS_SERVICE, after, sub, test_file

REQUEST = """
Add `reports.refund_rate_percent(conn)`: the share of revenue that has been refunded, as a whole percent rounded half
up. Revenue is the sum of the totals of paid and shipped orders; refunded is the sum of all refunds on those orders.
With no revenue it returns 0.
"""

APPLIES = ("money", "tests")

TESTS = '''
from orderdesk.services import refunds as refunds_service
from orderdesk.services import reports as reports_service
from tests.factories import make_order


def _order(conn, price_cents=1000, status="paid"):
    return make_order(conn, items=[{"sku": "A", "quantity": 1, "unit_price_cents": price_cents}], status=status)


def test_no_revenue_is_zero(conn):
    assert reports_service.refund_rate_percent(conn) == 0
    _order(conn, status="open")
    assert reports_service.refund_rate_percent(conn) == 0


def test_no_refunds_is_zero(conn):
    _order(conn)
    assert reports_service.refund_rate_percent(conn) == 0


def test_rate_rounds_half_up(conn):
    order = _order(conn)  # total 1083
    refunds_service.refund_order(conn, order["id"], 27, "x", "tests")  # 2.49 percent
    assert reports_service.refund_rate_percent(conn) == 2
    refunds_service.refund_order(conn, order["id"], 1, "x", "tests")  # 2.585 percent
    assert reports_service.refund_rate_percent(conn) == 3


def test_open_orders_do_not_count_as_revenue(conn):
    order = _order(conn)
    _order(conn, 9000, status="open")
    refunds_service.refund_order(conn, order["id"], order["total_cents"], "all", "tests")
    assert reports_service.refund_rate_percent(conn) == 100
'''

SOLUTION = [
    sub(REPORTS_SERVICE, "from typing import Any\n", "from typing import Any\n\nfrom orderdesk import money\n"),
    after(
        REPORTS_SERVICE,
        "    return [dict(row) for row in rows]\n",
        '''

def refund_rate_percent(conn: sqlite3.Connection) -> int:
    """Refunded share of paid and shipped revenue as a whole percent, rounded half up; 0 without revenue."""
    revenue_cents = int(conn.execute("SELECT COALESCE(SUM(total_cents), 0) FROM orders WHERE status IN ('paid', 'shipped')").fetchone()[0])
    refunded_cents = int(
        conn.execute(
            "SELECT COALESCE(SUM(r.amount_cents), 0) FROM refunds r JOIN orders o ON o.id = r.order_id "
            "WHERE o.status IN ('paid', 'shipped')"
        ).fetchone()[0]
    )
    return money.round_div(refunded_cents * 100, revenue_cents) if revenue_cents else 0
''',
    ),
    test_file(
        "report_refund_rate",
        '''
from orderdesk.services import reports as reports_service


def test_rate_without_orders_is_zero(conn):
    assert reports_service.refund_rate_percent(conn) == 0
''',
    ),
]

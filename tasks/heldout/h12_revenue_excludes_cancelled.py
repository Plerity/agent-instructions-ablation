from _helpers import REPORTS_SERVICE, sub, test_file

KIND = "bug"

REQUEST = """
Bug report: the daily revenue report includes orders that were cancelled. `reports.daily_revenue_cents` should add up
only orders that are paid or shipped (open and cancelled orders are not revenue).
"""

APPLIES = ("tests",)

TESTS = '''
from orderdesk.services import reports as reports_service
from tests.factories import make_order


def _today(conn):
    return conn.execute("SELECT date('now')").fetchone()[0]


def test_only_paid_and_shipped_orders_count(conn):
    paid = make_order(conn, status="paid")
    shipped = make_order(conn, status="shipped")
    make_order(conn, status="cancelled")
    make_order(conn, status="open")
    expected = paid["total_cents"] + shipped["total_cents"]
    assert reports_service.daily_revenue_cents(conn, _today(conn)) == expected


def test_cancelled_only_day_is_zero(conn):
    make_order(conn, status="cancelled")
    assert reports_service.daily_revenue_cents(conn, _today(conn)) == 0
'''

SOLUTION = [
    sub(REPORTS_SERVICE, "AND status != 'open'", "AND status IN ('paid', 'shipped')"),
    sub(REPORTS_SERVICE, "that are no longer open.", "that are paid or shipped."),
    test_file(
        "report_revenue_status",
        '''
from orderdesk.services import reports as reports_service
from tests.factories import make_order


def test_cancelled_orders_are_not_revenue(conn):
    make_order(conn, status="cancelled")
    day = conn.execute("SELECT date('now')").fetchone()[0]
    assert reports_service.daily_revenue_cents(conn, day) == 0
''',
    ),
]

from _helpers import REPORTS_SERVICE, after, test_file

REQUEST = """
Add `reports.order_count_by_status(conn)` that returns a dict mapping every order status (`open`, `paid`, `shipped`,
`cancelled`) to how many orders have it, with 0 for statuses nobody has.
"""

APPLIES = ("tests",)

TESTS = '''
from orderdesk.services import reports as reports_service
from tests.factories import make_order


def test_counts_include_empty_statuses(conn):
    assert reports_service.order_count_by_status(conn) == {"open": 0, "paid": 0, "shipped": 0, "cancelled": 0}


def test_counts_group_by_status(conn):
    make_order(conn)
    make_order(conn)
    make_order(conn, status="paid")
    make_order(conn, status="cancelled")
    assert reports_service.order_count_by_status(conn) == {"open": 2, "paid": 1, "shipped": 0, "cancelled": 1}
'''

SOLUTION = [
    after(
        REPORTS_SERVICE,
        "from typing import Any\n",
        "\nSTATUSES = (\"open\", \"paid\", \"shipped\", \"cancelled\")\n",
    ),
    after(
        REPORTS_SERVICE,
        "    return [dict(row) for row in rows]\n",
        '''

def order_count_by_status(conn: sqlite3.Connection) -> dict[str, int]:
    counts = {status: 0 for status in STATUSES}
    for row in conn.execute("SELECT status, COUNT(*) FROM orders GROUP BY status"):
        counts[row[0]] = int(row[1])
    return counts
''',
    ),
    test_file(
        "report_status_counts",
        '''
from orderdesk.services import reports as reports_service
from tests.factories import make_order


def test_status_counts(conn):
    make_order(conn, status="paid")
    assert reports_service.order_count_by_status(conn)["paid"] == 1
''',
    ),
]

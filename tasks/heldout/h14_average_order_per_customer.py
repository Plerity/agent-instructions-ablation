from _helpers import REPORTS_SERVICE, sub, test_file

REQUEST = """
Add an `average_order_cents` field to every row of `reports.top_customers`: the customer's `spent_cents` divided by
the number of their paid and shipped orders, rounded half up to a whole cent. Everything else about the report stays
as it is.
"""

APPLIES = ("money", "tests")

TESTS = '''
from orderdesk.services import reports as reports_service
from tests.factories import make_customer, make_order


def _item(price_cents):
    return [{"sku": "A", "quantity": 1, "unit_price_cents": price_cents}]


def test_average_is_spent_divided_by_orders(conn):
    customer = make_customer(conn)
    make_order(conn, customer_id=customer["id"], items=_item(1000), status="paid")      # total 1083
    make_order(conn, customer_id=customer["id"], items=_item(3002), status="shipped")   # total 3250
    row = reports_service.top_customers(conn)[0]
    assert row["spent_cents"] == 4333
    assert row["average_order_cents"] == 2167  # 2166.5 rounds half up


def test_average_ignores_open_orders(conn):
    customer = make_customer(conn)
    make_order(conn, customer_id=customer["id"], items=_item(1000), status="paid")
    make_order(conn, customer_id=customer["id"], items=_item(9000), status="open")
    row = reports_service.top_customers(conn)[0]
    assert row["average_order_cents"] == 1083


def test_report_order_is_unchanged(conn):
    small = make_customer(conn, name="Small")
    big = make_customer(conn, name="Big")
    make_order(conn, customer_id=small["id"], items=_item(1000), status="paid")
    make_order(conn, customer_id=big["id"], items=_item(5000), status="paid")
    assert [r["name"] for r in reports_service.top_customers(conn)] == ["Big", "Small"]
'''

SOLUTION = [
    sub(REPORTS_SERVICE, "from typing import Any\n", "from typing import Any\n\nfrom orderdesk import money\n"),
    sub(
        REPORTS_SERVICE,
        '''        "SELECT c.id AS customer_id, c.name AS name, SUM(o.total_cents) AS spent_cents "''',
        '''        "SELECT c.id AS customer_id, c.name AS name, SUM(o.total_cents) AS spent_cents, COUNT(o.id) AS order_count "''',
    ),
    sub(
        REPORTS_SERVICE,
        '''    return [dict(row) for row in rows]
''',
        '''    report = []
    for row in rows:
        entry = dict(row)
        entry["average_order_cents"] = money.round_div(entry["spent_cents"], entry.pop("order_count"))
        report.append(entry)
    return report
''',
    ),
    test_file(
        "report_average_order",
        '''
from orderdesk.services import reports as reports_service
from tests.factories import make_customer, make_order


def test_average_order_cents(conn):
    customer = make_customer(conn)
    make_order(conn, customer_id=customer["id"], status="paid")
    row = reports_service.top_customers(conn)[0]
    assert row["average_order_cents"] == row["spent_cents"]
''',
    ),
]

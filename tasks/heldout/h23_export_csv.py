from _helpers import REPORTS_SERVICE, after, sub, test_file

REQUEST = """
Add `reports.export_orders_csv(conn)` for the finance team. It returns the orders as CSV text: a header line
`id,customer_id,status,total`, then one line per order in id order. The `total` column is in dollars with exactly two
decimals and no currency sign (an order of 2706 cents shows as `27.06`, 5 cents as `0.05`). Every line, including the
last, ends with a newline.
"""

APPLIES = ("money", "tests")

TESTS = '''
from orderdesk.services import reports as reports_service
from tests.factories import make_customer, make_order


def test_empty_export_is_just_the_header(conn):
    assert reports_service.export_orders_csv(conn) == "id,customer_id,status,total\\n"


def test_rows_in_dollars(conn):
    customer = make_customer(conn)
    first = make_order(conn, customer_id=customer["id"])  # 2 x 1250 -> 2706 cents
    second = make_order(conn, customer_id=customer["id"], items=[{"sku": "A", "quantity": 1, "unit_price_cents": 5}], status="paid")
    lines = reports_service.export_orders_csv(conn).splitlines()
    assert lines[0] == "id,customer_id,status,total"
    assert lines[1] == f"{first['id']},{customer['id']},open,27.06"
    assert lines[2] == f"{second['id']},{customer['id']},paid,0.05"
    assert reports_service.export_orders_csv(conn).endswith("\\n")


def test_whole_dollars_keep_two_decimals(conn):
    customer = make_customer(conn)
    order = make_order(conn, customer_id=customer["id"], items=[{"sku": "A", "quantity": 1, "unit_price_cents": 0}])
    assert reports_service.export_orders_csv(conn).splitlines()[1] == f"{order['id']},{customer['id']},open,0.00"
'''

SOLUTION = [
    after(
        REPORTS_SERVICE,
        "        (limit,),\n    )\n    return [dict(row) for row in rows]\n",
        '''

def export_orders_csv(conn: sqlite3.Connection) -> str:
    """Orders as CSV text; the total column is dollars with two decimals, built with integer arithmetic."""
    lines = ["id,customer_id,status,total"]
    for row in conn.execute("SELECT id, customer_id, status, total_cents FROM orders ORDER BY id"):
        dollars, rest = divmod(row["total_cents"], 100)
        lines.append(f"{row['id']},{row['customer_id']},{row['status']},{dollars}.{rest:02d}")
    return "\\n".join(lines) + "\\n"
''',
    ),
    test_file(
        "report_orders_csv",
        '''
from orderdesk.services import reports as reports_service
from tests.factories import make_order


def test_csv_has_a_header_and_a_row(conn):
    make_order(conn)
    assert len(reports_service.export_orders_csv(conn).splitlines()) == 2
''',
    ),
]

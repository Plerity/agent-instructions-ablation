from _helpers import REFUNDS_SERVICE, sub, test_file

KIND = "bug"

REQUEST = """
Bug report: the `tax_portion_cents` that `refunds.refund_order` returns is sometimes a cent too low. The tax inside a
partial refund should be the refund's share of the order's tax, rounded half up to a whole cent, the same way the
rest of the money code rounds. A full refund must still report exactly the order's tax.
"""

APPLIES = ("money", "tests")

TESTS = '''
from orderdesk.services import refunds as refunds_service
from tests.factories import make_order


def _order(conn):
    # one item of 1000 cents: tax 83, total 1083
    return make_order(conn, items=[{"sku": "A", "quantity": 1, "unit_price_cents": 1000}], status="paid")


def test_partial_refund_tax_rounds_half_up(conn):
    order = _order(conn)
    refund = refunds_service.refund_order(conn, order["id"], 600, "partial", "tests")  # 45.98 cents of tax
    assert refund["tax_portion_cents"] == 46


def test_partial_refund_tax_that_rounds_down(conn):
    order = _order(conn)
    refund = refunds_service.refund_order(conn, order["id"], 500, "partial", "tests")  # 38.32 cents of tax
    assert refund["tax_portion_cents"] == 38


def test_full_refund_reports_all_the_tax(conn):
    order = _order(conn)
    refund = refunds_service.refund_order(conn, order["id"], order["total_cents"], "full", "tests")
    assert refund["tax_portion_cents"] == order["tax_cents"]
'''

SOLUTION = [
    sub(REFUNDS_SERVICE, "from orderdesk import audit\n", "from orderdesk import audit, money\n"),
    sub(
        REFUNDS_SERVICE,
        'tax_portion_cents = amount_cents * order["tax_cents"] // order["total_cents"]',
        'tax_portion_cents = money.round_div(amount_cents * order["tax_cents"], order["total_cents"])',
    ),
    test_file(
        "refund_tax_rounding",
        '''
from orderdesk.services import refunds as refunds_service
from tests.factories import make_order


def test_tax_portion_rounds_half_up(conn):
    order = make_order(conn, items=[{"sku": "A", "quantity": 1, "unit_price_cents": 1000}], status="paid")
    assert refunds_service.refund_order(conn, order["id"], 600, "partial", "tests")["tax_portion_cents"] == 46
''',
    ),
]

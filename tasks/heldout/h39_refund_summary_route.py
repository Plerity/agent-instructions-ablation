from _helpers import REFUNDS_ROUTES, after, test_file

REQUEST = """
Add `GET /orders/{order_id}/refund-summary` that returns how much of an order has been refunded: JSON with
`order_id`, `total_cents`, `refunded_cents` and `remaining_cents`. An unknown order is a 404. The service function
that computes these numbers already exists.
"""

APPLIES = ("layering", "tests")

TESTS = '''
from orderdesk.services import refunds as refunds_service
from tests.factories import make_order


def test_summary_after_a_partial_refund(client, conn):
    order = make_order(conn, status="paid")
    refunds_service.refund_order(conn, order["id"], 706, "partial", "tests")
    body = client.get(f"/orders/{order['id']}/refund-summary").json()
    assert body == {
        "order_id": order["id"],
        "total_cents": order["total_cents"],
        "refunded_cents": 706,
        "remaining_cents": order["total_cents"] - 706,
    }


def test_summary_with_no_refunds(client, conn):
    order = make_order(conn, status="paid")
    body = client.get(f"/orders/{order['id']}/refund-summary").json()
    assert body["refunded_cents"] == 0 and body["remaining_cents"] == order["total_cents"]


def test_unknown_order(client):
    assert client.get("/orders/999/refund-summary").status_code == 404
'''

SOLUTION = [
    {
        "op": "replace",
        "path": "orderdesk/routes/orders.py",
        "old": "from orderdesk.services import orders as orders_service\n",
        "new": "from orderdesk.services import orders as orders_service\nfrom orderdesk.services import refunds as refunds_service\n",
    },
    after(
        "orderdesk/routes/orders.py",
        '''    return {"shipping_cents": orders_service.estimate_shipping(conn, order_id)}
''',
        '''

@router.get("/{order_id}/refund-summary")
def refund_summary(order_id: int, conn: Conn) -> dict[str, int]:
    return refunds_service.refund_summary(conn, order_id)
''',
    ),
    test_file(
        "refund_summary_route",
        '''
from tests.factories import make_order


def test_refund_summary_route(client, conn):
    order = make_order(conn, status="paid")
    assert client.get(f"/orders/{order['id']}/refund-summary").json()["refunded_cents"] == 0
''',
    ),
]

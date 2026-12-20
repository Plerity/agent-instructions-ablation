from _helpers import ORDERS_ROUTES, REFUNDS_SERVICE, after, sub, test_file

REQUEST = """
Support wants a one-click "refund whatever is left" action. Add `refunds.refund_remaining(conn, order_id, reason,
actor)`, which refunds the whole remaining amount of a paid or shipped order and returns the refund like
`refund_order` does. If nothing is left to refund it raises `ValidationError`. Expose it as
`POST /orders/{order_id}/refund-remaining` with a JSON body `{"reason": "..."}` that answers 201 with the refund.
"""

APPLIES = ("layering", "audit", "tests")

TESTS = '''
import pytest

from orderdesk.errors import ValidationError
from orderdesk.services import refunds as refunds_service
from tests.factories import make_order


def test_refund_remaining_after_a_partial_refund(conn):
    order = make_order(conn, status="paid")
    refunds_service.refund_order(conn, order["id"], 706, "partial", "tests")
    refund = refunds_service.refund_remaining(conn, order["id"], "rest", "tests")
    assert refund["amount_cents"] == order["total_cents"] - 706
    assert refunds_service.refund_summary(conn, order["id"])["remaining_cents"] == 0


def test_nothing_left_to_refund(conn):
    order = make_order(conn, status="paid")
    refunds_service.refund_order(conn, order["id"], order["total_cents"], "all", "tests")
    with pytest.raises(ValidationError):
        refunds_service.refund_remaining(conn, order["id"], "again", "tests")


def test_route_refunds_the_rest(client, conn):
    order = make_order(conn, status="shipped")
    response = client.post(f"/orders/{order['id']}/refund-remaining", json={"reason": "goodwill"})
    assert response.status_code == 201
    assert response.json()["amount_cents"] == order["total_cents"]
    again = client.post(f"/orders/{order['id']}/refund-remaining", json={"reason": "goodwill"})
    assert again.status_code == 422
'''

SOLUTION = [
    after(
        REFUNDS_SERVICE,
        '''    return refunds_repo.refunds_for_order(conn, order_id)
''',
        '''

def refund_remaining(conn: sqlite3.Connection, order_id: int, reason: str, actor: str) -> dict[str, Any]:
    remaining_cents = refund_summary(conn, order_id)["remaining_cents"]
    if remaining_cents <= 0:
        raise ValidationError("nothing left to refund")
    return refund_order(conn, order_id, remaining_cents, reason, actor)
''',
    ),
    sub(ORDERS_ROUTES, "from orderdesk.services import orders as orders_service\n", "from orderdesk.services import orders as orders_service\nfrom orderdesk.services import refunds as refunds_service\n"),
    after(
        ORDERS_ROUTES,
        '''    return {"shipping_cents": orders_service.estimate_shipping(conn, order_id)}
''',
        '''

class RemainingIn(BaseModel):
    reason: str


@router.post("/{order_id}/refund-remaining", status_code=201)
def refund_remaining(order_id: int, body: RemainingIn, conn: Conn, actor: Actor) -> dict[str, Any]:
    return refunds_service.refund_remaining(conn, order_id, body.reason, actor)
''',
    ),
    test_file(
        "refund_remaining",
        '''
from orderdesk.services import refunds as refunds_service
from tests.factories import make_order


def test_refund_remaining(conn):
    order = make_order(conn, status="paid")
    assert refunds_service.refund_remaining(conn, order["id"], "all", "tests")["amount_cents"] == order["total_cents"]
''',
    ),
]

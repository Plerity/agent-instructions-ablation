import pytest

from orderdesk.errors import OrderStateError, ValidationError
from orderdesk.services import refunds as refunds_service
from tests.factories import make_order


def test_refund_paid_order(conn):
    order = make_order(conn, status="paid")
    refund = refunds_service.refund_order(conn, order["id"], 1000, "damaged", "tests")
    assert refund["amount_cents"] == 1000
    assert refunds_service.refund_summary(conn, order["id"])["refunded_cents"] == 1000


def test_cannot_refund_open_order(conn):
    order = make_order(conn)
    with pytest.raises(OrderStateError):
        refunds_service.refund_order(conn, order["id"], 100, "changed mind", "tests")


def test_cannot_refund_more_than_remaining(conn):
    order = make_order(conn, status="paid")
    with pytest.raises(ValidationError):
        refunds_service.refund_order(conn, order["id"], order["total_cents"] + 1, "too much", "tests")


def test_tax_portion_of_full_refund(conn):
    order = make_order(conn, status="paid")
    refund = refunds_service.refund_order(conn, order["id"], order["total_cents"], "full", "tests")
    assert refund["tax_portion_cents"] == order["tax_cents"]

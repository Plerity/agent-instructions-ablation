import pytest

from orderdesk import audit
from orderdesk.errors import NotFound, OrderStateError, ValidationError
from orderdesk.services import orders as orders_service
from tests.factories import make_customer, make_order


def test_create_order_totals(conn):
    customer = make_customer(conn)
    order = orders_service.create_order(
        conn,
        customer["id"],
        [{"sku": "A", "quantity": 2, "unit_price_cents": 1000}, {"sku": "B", "quantity": 1, "unit_price_cents": 500}],
        actor="tests",
    )
    assert order["subtotal_cents"] == 2500
    assert order["tax_cents"] == 206
    assert order["total_cents"] == 2706
    assert [item["sku"] for item in order["items"]] == ["A", "B"]


def test_create_order_is_audited(conn):
    order = make_order(conn)
    entries = audit.list_entries(conn, entity="order", entity_id=order["id"])
    assert [entry["action"] for entry in entries] == ["order.created"]


def test_create_order_rejects_empty_items(conn):
    customer = make_customer(conn)
    with pytest.raises(ValidationError):
        orders_service.create_order(conn, customer["id"], [], actor="tests")


def test_create_order_unknown_customer(conn):
    with pytest.raises(NotFound):
        orders_service.create_order(conn, 999, [{"sku": "A", "quantity": 1, "unit_price_cents": 100}], actor="tests")


def test_status_flow(conn):
    order = make_order(conn)
    assert orders_service.mark_paid(conn, order["id"], "tests")["status"] == "paid"
    assert orders_service.ship_order(conn, order["id"], "tests")["status"] == "shipped"


def test_cannot_ship_unpaid_order(conn):
    order = make_order(conn)
    with pytest.raises(OrderStateError):
        orders_service.ship_order(conn, order["id"], "tests")


def test_cancel_open_order(conn):
    order = make_order(conn)
    assert orders_service.cancel_order(conn, order["id"], "tests")["status"] == "cancelled"


def test_list_orders_by_customer(conn):
    first = make_customer(conn)
    second = make_customer(conn)
    make_order(conn, customer_id=first["id"])
    make_order(conn, customer_id=second["id"])
    listed = orders_service.list_orders(conn, customer_id=first["id"])
    assert [row["customer_id"] for row in listed] == [first["id"]]


def test_estimate_shipping(conn, http_server, monkeypatch):
    order = make_order(conn)
    http_server.add("GET", "/rates", {"shipping_cents": 799})
    monkeypatch.setenv("ORDERDESK_WAREHOUSE_URL", http_server.url)
    assert orders_service.estimate_shipping(conn, order["id"]) == 799

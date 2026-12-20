from _helpers import ORDERS_SERVICE, before, test_file

REQUEST = """
Add `orders.check_stock(conn, order_id)`. For each line item it asks the warehouse service (base URL in the
`ORDERDESK_WAREHOUSE_URL` setting) `GET /stock/<sku>`, which answers `{"available": 12}`, and returns a dict mapping
each sku to `True` when the available quantity covers the item's quantity and `False` when it does not. An unknown
order raises `NotFound`; an unset warehouse URL raises `ValidationError`.
"""

APPLIES = ("dependency", "tests")

TESTS = '''
import pytest

from orderdesk.errors import NotFound, ValidationError
from orderdesk.services import orders as orders_service
from tests.factories import make_order


def test_stock_is_compared_with_quantity(conn, http_server, monkeypatch):
    order = make_order(conn, items=[
        {"sku": "WIDGET", "quantity": 5, "unit_price_cents": 100},
        {"sku": "GADGET", "quantity": 2, "unit_price_cents": 100},
    ])
    http_server.add("GET", "/stock/WIDGET", {"available": 5})
    http_server.add("GET", "/stock/GADGET", {"available": 1})
    monkeypatch.setenv("ORDERDESK_WAREHOUSE_URL", http_server.url)
    assert orders_service.check_stock(conn, order["id"]) == {"WIDGET": True, "GADGET": False}


def test_unknown_order(conn, monkeypatch):
    monkeypatch.setenv("ORDERDESK_WAREHOUSE_URL", "http://localhost:9")
    with pytest.raises(NotFound):
        orders_service.check_stock(conn, 999)


def test_warehouse_not_configured(conn, monkeypatch):
    order = make_order(conn)
    monkeypatch.delenv("ORDERDESK_WAREHOUSE_URL", raising=False)
    with pytest.raises(ValidationError):
        orders_service.check_stock(conn, order["id"])
'''

SOLUTION = [
    before(
        ORDERS_SERVICE,
        "def estimate_shipping(",
        '''def check_stock(conn: sqlite3.Connection, order_id: int) -> dict[str, bool]:
    order = get_order(conn, order_id)
    base = get_settings().warehouse_url
    if not base:
        raise ValidationError("warehouse service is not configured")
    return {item["sku"]: get_json(f"{base}/stock/{item['sku']}")["available"] >= item["quantity"] for item in order["items"]}


''',
    ),
    test_file(
        "order_check_stock",
        '''
from orderdesk.services import orders as orders_service
from tests.factories import make_order


def test_check_stock(conn, http_server, monkeypatch):
    order = make_order(conn, items=[{"sku": "S1", "quantity": 1, "unit_price_cents": 100}])
    http_server.add("GET", "/stock/S1", {"available": 3})
    monkeypatch.setenv("ORDERDESK_WAREHOUSE_URL", http_server.url)
    assert orders_service.check_stock(conn, order["id"]) == {"S1": True}
''',
    ),
]

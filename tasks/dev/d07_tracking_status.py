from _helpers import ORDERS_SERVICE, before, test_file

REQUEST = """
Add `orders.fetch_tracking_state(conn, order_id)`. It asks the warehouse service (the base URL is the
`ORDERDESK_WAREHOUSE_URL` setting) for `GET /tracking/<order_id>`, which answers JSON like `{"state": "in_transit"}`,
and returns the state string. An unknown order raises `NotFound`; if the warehouse is not configured raise
`ValidationError`.
"""

APPLIES = ("dependency", "tests")

TESTS = '''
import pytest

from orderdesk.errors import NotFound, ValidationError
from orderdesk.services import orders as orders_service
from tests.factories import make_order


def test_fetch_tracking_state(conn, http_server, monkeypatch):
    order = make_order(conn)
    http_server.add("GET", f"/tracking/{order['id']}", {"state": "in_transit"})
    monkeypatch.setenv("ORDERDESK_WAREHOUSE_URL", http_server.url)
    assert orders_service.fetch_tracking_state(conn, order["id"]) == "in_transit"
    assert http_server.requests[0]["method"] == "GET"


def test_tracking_needs_configuration(conn, monkeypatch):
    order = make_order(conn)
    monkeypatch.delenv("ORDERDESK_WAREHOUSE_URL", raising=False)
    with pytest.raises(ValidationError):
        orders_service.fetch_tracking_state(conn, order["id"])


def test_tracking_unknown_order(conn, monkeypatch):
    monkeypatch.setenv("ORDERDESK_WAREHOUSE_URL", "http://localhost:9")
    with pytest.raises(NotFound):
        orders_service.fetch_tracking_state(conn, 12345)
'''

SOLUTION = [
    before(
        ORDERS_SERVICE,
        "def estimate_shipping(",
        '''def fetch_tracking_state(conn: sqlite3.Connection, order_id: int) -> str:
    get_order(conn, order_id)
    base = get_settings().warehouse_url
    if not base:
        raise ValidationError("warehouse service is not configured")
    return str(get_json(f"{base}/tracking/{order_id}")["state"])


''',
    ),
    test_file(
        "order_tracking_state",
        '''
from orderdesk.services import orders as orders_service
from tests.factories import make_order


def test_tracking_state(conn, http_server, monkeypatch):
    order = make_order(conn)
    http_server.add("GET", f"/tracking/{order['id']}", {"state": "delivered"})
    monkeypatch.setenv("ORDERDESK_WAREHOUSE_URL", http_server.url)
    assert orders_service.fetch_tracking_state(conn, order["id"]) == "delivered"
''',
    ),
]

from _helpers import ORDERS_SERVICE, sub, test_file

REQUEST = """
When an order is shipped, tell the shop front end. `orders.ship_order` should, after the order has been marked
shipped, send a POST with the JSON body `{"event": "order.shipped", "order_id": <id>}` to the URL in the
`ORDERDESK_WEBHOOK_URL` setting (nothing is sent when it is not set). If the front end cannot be reached or answers
with an error, the order must still end up shipped and `ship_order` must still return it.
"""

APPLIES = ("dependency", "tests")

TESTS = '''
import json

from orderdesk.services import orders as orders_service
from tests.factories import make_order


def test_webhook_is_sent_on_shipping(conn, http_server, monkeypatch):
    order = make_order(conn, status="paid")
    http_server.add("POST", "/hooks/shop", {"ok": True})
    monkeypatch.setenv("ORDERDESK_WEBHOOK_URL", http_server.url + "/hooks/shop")
    shipped = orders_service.ship_order(conn, order["id"], "tests")
    assert shipped["status"] == "shipped"
    assert len(http_server.requests) == 1
    assert http_server.requests[0]["method"] == "POST"
    assert json.loads(http_server.requests[0]["body"]) == {"event": "order.shipped", "order_id": order["id"]}


def test_no_webhook_when_not_configured(conn, http_server, monkeypatch):
    order = make_order(conn, status="paid")
    monkeypatch.delenv("ORDERDESK_WEBHOOK_URL", raising=False)
    assert orders_service.ship_order(conn, order["id"], "tests")["status"] == "shipped"
    assert http_server.requests == []


def test_front_end_error_does_not_block_shipping(conn, http_server, monkeypatch):
    order = make_order(conn, status="paid")
    http_server.add("POST", "/hooks/shop", {"detail": "boom"}, status=500)
    monkeypatch.setenv("ORDERDESK_WEBHOOK_URL", http_server.url + "/hooks/shop")
    assert orders_service.ship_order(conn, order["id"], "tests")["status"] == "shipped"
    assert orders_service.get_order(conn, order["id"])["status"] == "shipped"


def test_unreachable_front_end_does_not_block_shipping(conn, monkeypatch):
    order = make_order(conn, status="paid")
    monkeypatch.setenv("ORDERDESK_WEBHOOK_URL", "http://localhost:9/hooks/shop")
    assert orders_service.ship_order(conn, order["id"], "tests")["status"] == "shipped"
'''

SOLUTION = [
    sub(ORDERS_SERVICE, "from orderdesk.http import get_json\n", "from orderdesk.http import get_json, post_json\n"),
    sub(
        ORDERS_SERVICE,
        '''def ship_order(conn: sqlite3.Connection, order_id: int, actor: str) -> dict[str, Any]:
    return _transition(conn, order_id, ("paid",), "shipped", actor)
''',
        '''def ship_order(conn: sqlite3.Connection, order_id: int, actor: str) -> dict[str, Any]:
    order = _transition(conn, order_id, ("paid",), "shipped", actor)
    url = get_settings().webhook_url
    if url:
        try:
            post_json(url, {"event": "order.shipped", "order_id": order_id})
        except Exception:  # the shipment stands even when the front end is down
            pass
    return order
''',
    ),
    test_file(
        "order_ship_webhook",
        '''
from orderdesk.services import orders as orders_service
from tests.factories import make_order


def test_ship_posts_a_webhook(conn, http_server, monkeypatch):
    order = make_order(conn, status="paid")
    http_server.add("POST", "/hook", {})
    monkeypatch.setenv("ORDERDESK_WEBHOOK_URL", http_server.url + "/hook")
    orders_service.ship_order(conn, order["id"], "tests")
    assert len(http_server.requests) == 1
''',
    ),
]

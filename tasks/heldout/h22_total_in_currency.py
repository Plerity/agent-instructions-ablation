from _helpers import CONFIG, ORDERS_SERVICE, before, sub, test_file

REQUEST = """
Add `orders.total_in_currency(conn, order_id, currency)`: the order's total converted into another currency, as whole
minor units (cents) rounded half up. The exchange rate comes from the rates service, whose base URL is in the
`ORDERDESK_RATES_URL` setting: `GET /rates/<currency>` answers `{"rate_bps": 9250}`, meaning one unit of the order's
currency is 9250 basis points (0.925) of the target currency. An unknown order raises `NotFound`; an unset rates URL
raises `ValidationError`.
"""

APPLIES = ("money", "dependency", "tests")

TESTS = '''
import pytest

from orderdesk.errors import NotFound, ValidationError
from orderdesk.services import orders as orders_service
from tests.factories import make_order


def test_total_is_converted_with_the_rate(conn, http_server, monkeypatch):
    order = make_order(conn, items=[{"sku": "A", "quantity": 1, "unit_price_cents": 1000}])  # total 1083
    http_server.add("GET", "/rates/EUR", {"rate_bps": 9250})
    monkeypatch.setenv("ORDERDESK_RATES_URL", http_server.url)
    assert orders_service.total_in_currency(conn, order["id"], "EUR") == 1002  # 1001.775


def test_half_cent_rounds_up(conn, http_server, monkeypatch):
    order = make_order(conn, items=[{"sku": "A", "quantity": 1, "unit_price_cents": 1000}])  # total 1083
    http_server.add("GET", "/rates/XTS", {"rate_bps": 10000})
    monkeypatch.setenv("ORDERDESK_RATES_URL", http_server.url)
    assert orders_service.total_in_currency(conn, order["id"], "XTS") == 1083
    http_server.add("GET", "/rates/HLF", {"rate_bps": 5000})
    assert orders_service.total_in_currency(conn, order["id"], "HLF") == 542  # 541.5


def test_unknown_order(conn, monkeypatch):
    monkeypatch.setenv("ORDERDESK_RATES_URL", "http://localhost:9")
    with pytest.raises(NotFound):
        orders_service.total_in_currency(conn, 999, "EUR")


def test_rates_not_configured(conn, monkeypatch):
    order = make_order(conn)
    monkeypatch.delenv("ORDERDESK_RATES_URL", raising=False)
    with pytest.raises(ValidationError):
        orders_service.total_in_currency(conn, order["id"], "EUR")
'''

SOLUTION = [
    sub(CONFIG, "    webhook_url: str\n", "    webhook_url: str\n    rates_url: str\n"),
    sub(CONFIG, '        webhook_url=os.environ.get("ORDERDESK_WEBHOOK_URL", ""),\n', '        webhook_url=os.environ.get("ORDERDESK_WEBHOOK_URL", ""),\n        rates_url=os.environ.get("ORDERDESK_RATES_URL", ""),\n'),
    before(
        ORDERS_SERVICE,
        "def estimate_shipping(",
        '''def total_in_currency(conn: sqlite3.Connection, order_id: int, currency: str) -> int:
    order = get_order(conn, order_id)
    base = get_settings().rates_url
    if not base:
        raise ValidationError("rates service is not configured")
    rate_bps = int(get_json(f"{base}/rates/{currency}")["rate_bps"])
    return money.apply_bps(order["total_cents"], rate_bps)


''',
    ),
    test_file(
        "order_total_in_currency",
        '''
from orderdesk.services import orders as orders_service
from tests.factories import make_order


def test_total_in_currency(conn, http_server, monkeypatch):
    order = make_order(conn)
    http_server.add("GET", "/rates/GBP", {"rate_bps": 10000})
    monkeypatch.setenv("ORDERDESK_RATES_URL", http_server.url)
    assert orders_service.total_in_currency(conn, order["id"], "GBP") == order["total_cents"]
''',
    ),
]

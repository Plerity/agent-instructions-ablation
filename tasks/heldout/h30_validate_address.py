from _helpers import CONFIG, CUSTOMERS_SERVICE, after, sub, test_file

REQUEST = """
Add `customers.validate_address(conn, customer_id, address)`. It sends the address to the address-check service (base
URL in the `ORDERDESK_ADDRESS_URL` setting) with `POST /validate` and the JSON body `{"address": "<text>"}`. The
service answers `{"valid": true, "normalized": "1 Main St, Springfield"}` or `{"valid": false}`. When the address is
valid return the normalized text; when it is not valid raise `ValidationError`. An unknown customer raises
`NotFound`; an unset address-check URL raises `ValidationError`.
"""

APPLIES = ("dependency", "tests")

TESTS = '''
import pytest

from orderdesk.errors import NotFound, ValidationError
from orderdesk.services import customers as customers_service
from tests.factories import make_customer


def test_valid_address_returns_the_normalised_text(conn, http_server, monkeypatch):
    customer = make_customer(conn)
    http_server.add("POST", "/validate", {"valid": True, "normalized": "1 Main St, Springfield"})
    monkeypatch.setenv("ORDERDESK_ADDRESS_URL", http_server.url)
    assert customers_service.validate_address(conn, customer["id"], "1 main street springfield") == "1 Main St, Springfield"
    assert '"address"' in http_server.requests[0]["body"]
    assert "1 main street springfield" in http_server.requests[0]["body"]


def test_invalid_address(conn, http_server, monkeypatch):
    customer = make_customer(conn)
    http_server.add("POST", "/validate", {"valid": False})
    monkeypatch.setenv("ORDERDESK_ADDRESS_URL", http_server.url)
    with pytest.raises(ValidationError):
        customers_service.validate_address(conn, customer["id"], "nowhere")


def test_unknown_customer(conn, monkeypatch):
    monkeypatch.setenv("ORDERDESK_ADDRESS_URL", "http://localhost:9")
    with pytest.raises(NotFound):
        customers_service.validate_address(conn, 999, "x")


def test_service_not_configured(conn, monkeypatch):
    customer = make_customer(conn)
    monkeypatch.delenv("ORDERDESK_ADDRESS_URL", raising=False)
    with pytest.raises(ValidationError):
        customers_service.validate_address(conn, customer["id"], "x")
'''

SOLUTION = [
    sub(CONFIG, "    webhook_url: str\n", "    webhook_url: str\n    address_url: str\n"),
    sub(CONFIG, '        webhook_url=os.environ.get("ORDERDESK_WEBHOOK_URL", ""),\n', '        webhook_url=os.environ.get("ORDERDESK_WEBHOOK_URL", ""),\n        address_url=os.environ.get("ORDERDESK_ADDRESS_URL", ""),\n'),
    sub(CUSTOMERS_SERVICE, "from orderdesk.errors import NotFound, ValidationError\n", "from orderdesk.config import get_settings\nfrom orderdesk.errors import NotFound, ValidationError\nfrom orderdesk.http import post_json\n"),
    after(
        CUSTOMERS_SERVICE,
        '''    return customers_repo.list_customers(conn)
''',
        '''

def validate_address(conn: sqlite3.Connection, customer_id: int, address: str) -> str:
    get_customer(conn, customer_id)
    base = get_settings().address_url
    if not base:
        raise ValidationError("address service is not configured")
    answer = post_json(f"{base}/validate", {"address": address})
    if not answer.get("valid"):
        raise ValidationError("address was not recognised")
    return str(answer["normalized"])
''',
    ),
    test_file(
        "customer_validate_address",
        '''
from orderdesk.services import customers as customers_service
from tests.factories import make_customer


def test_validate_address(conn, http_server, monkeypatch):
    customer = make_customer(conn)
    http_server.add("POST", "/validate", {"valid": True, "normalized": "2 Side Rd"})
    monkeypatch.setenv("ORDERDESK_ADDRESS_URL", http_server.url)
    assert customers_service.validate_address(conn, customer["id"], "2 side road") == "2 Side Rd"
''',
    ),
]

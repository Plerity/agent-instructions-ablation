from _helpers import CONFIG, CUSTOMERS_SERVICE, after, sub, test_file

REQUEST = """
Add `customers.send_welcome(conn, customer_id)`. It asks the mail service (base URL in the `ORDERDESK_MAIL_URL`
setting) to send the welcome message: `POST /send` with the JSON body `{"to": "<customer email>", "template":
"welcome"}`. It returns `True` when the mail service accepts the request (status 200) and `False` when the mail
service answers with an error status. An unknown customer raises `NotFound`; an unset mail URL raises
`ValidationError`.
"""

APPLIES = ("dependency", "tests")

TESTS = '''
import json

import pytest

from orderdesk.errors import NotFound, ValidationError
from orderdesk.services import customers as customers_service
from tests.factories import make_customer


def test_welcome_is_sent_to_the_customers_address(conn, http_server, monkeypatch):
    customer = make_customer(conn, email="new@example.com")
    http_server.add("POST", "/send", {"queued": True})
    monkeypatch.setenv("ORDERDESK_MAIL_URL", http_server.url)
    assert customers_service.send_welcome(conn, customer["id"]) is True
    assert json.loads(http_server.requests[0]["body"]) == {"to": "new@example.com", "template": "welcome"}


def test_mail_service_error_gives_false(conn, http_server, monkeypatch):
    customer = make_customer(conn)
    http_server.add("POST", "/send", {"detail": "mailbox full"}, status=500)
    monkeypatch.setenv("ORDERDESK_MAIL_URL", http_server.url)
    assert customers_service.send_welcome(conn, customer["id"]) is False


def test_unknown_customer(conn, monkeypatch):
    monkeypatch.setenv("ORDERDESK_MAIL_URL", "http://localhost:9")
    with pytest.raises(NotFound):
        customers_service.send_welcome(conn, 999)


def test_mail_not_configured(conn, monkeypatch):
    customer = make_customer(conn)
    monkeypatch.delenv("ORDERDESK_MAIL_URL", raising=False)
    with pytest.raises(ValidationError):
        customers_service.send_welcome(conn, customer["id"])
'''

SOLUTION = [
    sub(CONFIG, "    webhook_url: str\n", "    webhook_url: str\n    mail_url: str\n"),
    sub(CONFIG, '        webhook_url=os.environ.get("ORDERDESK_WEBHOOK_URL", ""),\n', '        webhook_url=os.environ.get("ORDERDESK_WEBHOOK_URL", ""),\n        mail_url=os.environ.get("ORDERDESK_MAIL_URL", ""),\n'),
    sub(CUSTOMERS_SERVICE, "from typing import Any\n", "from typing import Any\n\nimport httpx\n"),
    sub(CUSTOMERS_SERVICE, "from orderdesk.errors import NotFound, ValidationError\n", "from orderdesk.config import get_settings\nfrom orderdesk.errors import NotFound, ValidationError\nfrom orderdesk.http import post_json\n"),
    after(
        CUSTOMERS_SERVICE,
        '''    return customers_repo.list_customers(conn)
''',
        '''

def send_welcome(conn: sqlite3.Connection, customer_id: int) -> bool:
    customer = get_customer(conn, customer_id)
    base = get_settings().mail_url
    if not base:
        raise ValidationError("mail service is not configured")
    try:
        post_json(f"{base}/send", {"to": customer["email"], "template": "welcome"})
    except httpx.HTTPStatusError:
        return False
    return True
''',
    ),
    test_file(
        "customer_welcome_mail",
        '''
from orderdesk.services import customers as customers_service
from tests.factories import make_customer


def test_welcome_mail(conn, http_server, monkeypatch):
    customer = make_customer(conn)
    http_server.add("POST", "/send", {})
    monkeypatch.setenv("ORDERDESK_MAIL_URL", http_server.url)
    assert customers_service.send_welcome(conn, customer["id"]) is True
''',
    ),
]

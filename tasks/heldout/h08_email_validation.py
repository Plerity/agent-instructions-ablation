from _helpers import CUSTOMERS_SERVICE, sub, test_file

KIND = "bug"

REQUEST = """
Bug report: customers were registered with addresses like "pat@" and "@example.com". `customers.create_customer`
should accept only addresses of the form `name@domain.tld`: some text, one `@`, then a domain that contains a dot with
text on both sides of it, and no spaces anywhere (after trimming the ends). Anything else raises `ValidationError`.
"""

APPLIES = ("tests",)

TESTS = '''
import pytest

from orderdesk.errors import ValidationError
from orderdesk.services import customers as customers_service


@pytest.mark.parametrize("email", ["pat@", "@example.com", "pat@example", "pat@.com", "pat@example.", "pat smith@example.com", "a@b@example.com", ""])
def test_malformed_addresses_are_rejected(conn, email):
    with pytest.raises(ValidationError):
        customers_service.create_customer(conn, email, "Pat", actor="tests")
    assert customers_service.list_customers(conn) == []


@pytest.mark.parametrize("email", ["pat@example.com", "pat.smith+tag@mail.example.co.uk", "p@x.io"])
def test_good_addresses_are_accepted(conn, email):
    assert customers_service.create_customer(conn, email, "Pat", actor="tests")["email"] == email
'''

SOLUTION = [
    sub(CUSTOMERS_SERVICE, "import sqlite3\nfrom typing import Any\n", "import re\nimport sqlite3\nfrom typing import Any\n"),
    sub(
        CUSTOMERS_SERVICE,
        "def create_customer(",
        "EMAIL_PATTERN = re.compile(r\"^[^@\\s]+@[^@\\s.]+(\\.[^@\\s.]+)+$\")\n\n\ndef create_customer(",
    ),
    sub(CUSTOMERS_SERVICE, '    if "@" not in email:\n        raise ValidationError("email must contain @")\n', '    email = email.strip()\n    if not EMAIL_PATTERN.match(email):\n        raise ValidationError("email must look like name@domain.tld")\n'),
    test_file(
        "customer_email_validation",
        '''
import pytest

from orderdesk.errors import ValidationError
from orderdesk.services import customers as customers_service


def test_address_without_a_domain_is_rejected(conn):
    with pytest.raises(ValidationError):
        customers_service.create_customer(conn, "pat@", "Pat", actor="tests")
''',
    ),
]

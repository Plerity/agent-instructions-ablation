from _helpers import CUSTOMERS_SERVICE, sub, test_file

KIND = "bug"

REQUEST = """
Bug report: "Pat@Example.com" and "pat@example.com" were registered as two different customers. Email addresses are
not case sensitive. `customers.create_customer` must treat them as the same address: a second registration that
differs only in case (or surrounding spaces) raises `ValidationError`, and the address is stored in lower case.
"""

APPLIES = ("tests",)

TESTS = '''
import pytest

from orderdesk.errors import ValidationError
from orderdesk.services import customers as customers_service


def test_email_is_stored_in_lower_case(conn):
    created = customers_service.create_customer(conn, "  Pat@Example.COM ", "Pat", actor="tests")
    assert created["email"] == "pat@example.com"


def test_same_address_in_another_case_is_a_duplicate(conn):
    customers_service.create_customer(conn, "pat@example.com", "Pat", actor="tests")
    with pytest.raises(ValidationError):
        customers_service.create_customer(conn, "PAT@example.com", "Pat Again", actor="tests")
    assert len(customers_service.list_customers(conn)) == 1
'''

SOLUTION = [
    sub(CUSTOMERS_SERVICE, '    if "@" not in email:\n', '    email = email.strip().lower()\n    if "@" not in email:\n'),
    test_file(
        "customer_email_case",
        '''
import pytest

from orderdesk.errors import ValidationError
from orderdesk.services import customers as customers_service


def test_duplicate_ignores_case(conn):
    customers_service.create_customer(conn, "a@example.com", "A", actor="tests")
    with pytest.raises(ValidationError):
        customers_service.create_customer(conn, "A@EXAMPLE.COM", "A", actor="tests")
''',
    ),
]

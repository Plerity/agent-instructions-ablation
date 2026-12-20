from _helpers import CUSTOMERS_REPO, CUSTOMERS_ROUTES, CUSTOMERS_SERVICE, migration, sub, test_file

REQUEST = """
Customers can have an optional phone number. `customers.create_customer` takes a new optional keyword argument
`phone` (default `None`). When given it must be digits only, between 7 and 15 of them, otherwise raise
`ValidationError`. `get_customer` returns it as `phone` (`None` when there is none). `POST /customers` accepts an
optional `phone` field in the JSON body and the response shows it.
"""

APPLIES = ("migration", "layering", "audit", "tests")

TESTS = '''
import pytest

from orderdesk.errors import ValidationError
from orderdesk.services import customers as customers_service


def test_phone_is_stored(conn):
    created = customers_service.create_customer(conn, "a@example.com", "Ann", actor="tests", phone="5551234567")
    assert customers_service.get_customer(conn, created["id"])["phone"] == "5551234567"


def test_phone_is_optional(conn):
    created = customers_service.create_customer(conn, "b@example.com", "Bo", actor="tests")
    assert customers_service.get_customer(conn, created["id"])["phone"] is None


@pytest.mark.parametrize("phone", ["12345", "555-123-4567", "1234567890123456", "55512345ab"])
def test_bad_phone_rejected(conn, phone):
    with pytest.raises(ValidationError):
        customers_service.create_customer(conn, "c@example.com", "Cy", actor="tests", phone=phone)


def test_route_accepts_phone(client):
    response = client.post("/customers", json={"email": "d@example.com", "name": "Di", "phone": "5559876543"})
    assert response.status_code == 201
    assert response.json()["phone"] == "5559876543"
    assert client.post("/customers", json={"email": "e@example.com", "name": "Ed", "phone": "x"}).status_code == 422
'''

SOLUTION = [
    migration("0006_add_customers_phone", "ALTER TABLE customers ADD COLUMN phone TEXT;", "ALTER TABLE customers DROP COLUMN phone;"),
    sub(
        CUSTOMERS_REPO,
        '''def insert_customer(conn: sqlite3.Connection, email: str, name: str) -> int:
    cursor = conn.execute("INSERT INTO customers (email, name) VALUES (?, ?)", (email, name))''',
        '''def insert_customer(conn: sqlite3.Connection, email: str, name: str, phone: str | None = None) -> int:
    cursor = conn.execute("INSERT INTO customers (email, name, phone) VALUES (?, ?, ?)", (email, name, phone))''',
    ),
    sub(
        CUSTOMERS_SERVICE,
        'def create_customer(conn: sqlite3.Connection, email: str, name: str, actor: str) -> dict[str, Any]:\n',
        'def create_customer(conn: sqlite3.Connection, email: str, name: str, actor: str, phone: str | None = None) -> dict[str, Any]:\n'
        '    if phone is not None and not (phone.isascii() and phone.isdigit() and 7 <= len(phone) <= 15):\n'
        '        raise ValidationError("phone must be 7 to 15 digits")\n',
    ),
    sub(CUSTOMERS_SERVICE, "customers_repo.insert_customer(conn, email, name.strip())", "customers_repo.insert_customer(conn, email, name.strip(), phone)"),
    sub(CUSTOMERS_ROUTES, "    name: str\n\n\n@router.post(", "    name: str\n    phone: str | None = None\n\n\n@router.post("),
    sub(CUSTOMERS_ROUTES, "create_customer(conn, body.email, body.name, actor)", "create_customer(conn, body.email, body.name, actor, body.phone)"),
    test_file(
        "customer_phone",
        '''
import pytest

from orderdesk.errors import ValidationError
from orderdesk.services import customers as customers_service


def test_phone_roundtrip(conn):
    created = customers_service.create_customer(conn, "p@example.com", "Pat", actor="tests", phone="5551234567")
    assert created["phone"] == "5551234567"
    with pytest.raises(ValidationError):
        customers_service.create_customer(conn, "q@example.com", "Quinn", actor="tests", phone="12")
''',
    ),
]

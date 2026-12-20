import pytest

from orderdesk import audit
from orderdesk.errors import NotFound, ValidationError
from orderdesk.services import customers as customers_service


def test_create_and_get_customer(conn):
    created = customers_service.create_customer(conn, "pat@example.com", "Pat Doe", actor="tests")
    assert customers_service.get_customer(conn, created["id"])["email"] == "pat@example.com"


def test_create_customer_is_audited(conn):
    created = customers_service.create_customer(conn, "pat@example.com", "Pat Doe", actor="tests")
    assert audit.list_entries(conn, entity="customer", entity_id=created["id"])[0]["action"] == "customer.created"


def test_duplicate_email_rejected(conn):
    customers_service.create_customer(conn, "pat@example.com", "Pat Doe", actor="tests")
    with pytest.raises(ValidationError):
        customers_service.create_customer(conn, "pat@example.com", "Someone Else", actor="tests")


def test_unknown_customer(conn):
    with pytest.raises(NotFound):
        customers_service.get_customer(conn, 42)


def test_rename_customer(conn):
    created = customers_service.create_customer(conn, "pat@example.com", "Pat Doe", actor="tests")
    assert customers_service.rename_customer(conn, created["id"], "Pat Roe", actor="tests")["name"] == "Pat Roe"

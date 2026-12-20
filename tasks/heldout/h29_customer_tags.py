from _helpers import CUSTOMERS_REPO, CUSTOMERS_SERVICE, after, migration, test_file

REQUEST = """
Support wants to label customers. Add `customers.add_tag(conn, customer_id, tag, actor)` and
`customers.list_tags(conn, customer_id)`. Tags are trimmed and lower-cased; a blank tag raises `ValidationError`;
adding a tag the customer already has is harmless and changes nothing. `list_tags` returns the customer's tags as a
list of strings sorted alphabetically. An unknown customer raises `NotFound` from both.
"""

APPLIES = ("migration", "audit", "tests")

TESTS = '''
import pytest

from orderdesk.errors import NotFound, ValidationError
from orderdesk.services import customers as customers_service
from tests.factories import make_customer


def test_tags_are_normalised_and_sorted(conn):
    customer = make_customer(conn)
    customers_service.add_tag(conn, customer["id"], "  VIP ", "tests")
    customers_service.add_tag(conn, customer["id"], "wholesale", "tests")
    customers_service.add_tag(conn, customer["id"], "Beta", "tests")
    assert customers_service.list_tags(conn, customer["id"]) == ["beta", "vip", "wholesale"]


def test_adding_a_tag_twice_is_harmless(conn):
    customer = make_customer(conn)
    customers_service.add_tag(conn, customer["id"], "vip", "tests")
    customers_service.add_tag(conn, customer["id"], "VIP", "tests")
    assert customers_service.list_tags(conn, customer["id"]) == ["vip"]


def test_tags_belong_to_one_customer(conn):
    first = make_customer(conn)
    second = make_customer(conn)
    customers_service.add_tag(conn, first["id"], "vip", "tests")
    assert customers_service.list_tags(conn, second["id"]) == []


def test_blank_tag_and_unknown_customer(conn):
    customer = make_customer(conn)
    with pytest.raises(ValidationError):
        customers_service.add_tag(conn, customer["id"], "   ", "tests")
    with pytest.raises(NotFound):
        customers_service.add_tag(conn, 999, "vip", "tests")
    with pytest.raises(NotFound):
        customers_service.list_tags(conn, 999)
'''

SOLUTION = [
    migration(
        "0006_create_customer_tags",
        """CREATE TABLE customer_tags (
    customer_id INTEGER NOT NULL REFERENCES customers (id),
    tag TEXT NOT NULL,
    PRIMARY KEY (customer_id, tag)
);""",
        "DROP TABLE customer_tags;",
    ),
    after(
        CUSTOMERS_REPO,
        'conn.execute("UPDATE customers SET name = ? WHERE id = ?", (name, customer_id))\n',
        '''

def insert_tag(conn: sqlite3.Connection, customer_id: int, tag: str) -> None:
    conn.execute("INSERT OR IGNORE INTO customer_tags (customer_id, tag) VALUES (?, ?)", (customer_id, tag))


def tags_for_customer(conn: sqlite3.Connection, customer_id: int) -> list[str]:
    rows = conn.execute("SELECT tag FROM customer_tags WHERE customer_id = ? ORDER BY tag", (customer_id,))
    return [row[0] for row in rows]
''',
    ),
    after(
        CUSTOMERS_SERVICE,
        '''    return customers_repo.list_customers(conn)
''',
        '''

def add_tag(conn: sqlite3.Connection, customer_id: int, tag: str, actor: str) -> None:
    get_customer(conn, customer_id)
    cleaned = tag.strip().lower()
    if not cleaned:
        raise ValidationError("a tag cannot be blank")
    with conn:
        customers_repo.insert_tag(conn, customer_id, cleaned)
        audit.record(conn, actor, "customer.tagged", "customer", customer_id, {"tag": cleaned})


def list_tags(conn: sqlite3.Connection, customer_id: int) -> list[str]:
    get_customer(conn, customer_id)
    return customers_repo.tags_for_customer(conn, customer_id)
''',
    ),
    test_file(
        "customer_tags",
        '''
from orderdesk.services import customers as customers_service
from tests.factories import make_customer


def test_tag_roundtrip(conn):
    customer = make_customer(conn)
    customers_service.add_tag(conn, customer["id"], "VIP", "tests")
    assert customers_service.list_tags(conn, customer["id"]) == ["vip"]
''',
    ),
]

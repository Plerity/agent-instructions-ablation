from _helpers import CUSTOMERS_REPO, CUSTOMERS_ROUTES, CUSTOMERS_SERVICE, after, before, test_file

REQUEST = """
Add customer search for the support desk. `customers.search_customers(conn, term)` returns the customers whose name or
email contains `term`, ignoring case, sorted by name (ignoring case) and then id. A blank term returns an empty list.
Expose it as `GET /customers/search?q=...`, which returns the same list.
"""

APPLIES = ("layering", "tests")

TESTS = '''
from orderdesk.services import customers as customers_service
from tests.factories import make_customer


def test_matches_name_or_email_ignoring_case(conn):
    by_name = make_customer(conn, email="x1@example.com", name="Alice Smithers")
    by_email = make_customer(conn, email="smith.jones@example.com", name="Bob")
    make_customer(conn, email="other@example.com", name="Carol")
    found = customers_service.search_customers(conn, "SMITH")
    assert [c["id"] for c in found] == [by_name["id"], by_email["id"]]


def test_results_are_sorted_by_name(conn):
    zed = make_customer(conn, email="a@example.com", name="zed match")
    amy = make_customer(conn, email="b@example.com", name="Amy match")
    assert [c["id"] for c in customers_service.search_customers(conn, "match")] == [amy["id"], zed["id"]]


def test_blank_term_finds_nothing(conn):
    make_customer(conn)
    assert customers_service.search_customers(conn, "   ") == []


def test_percent_sign_is_not_a_wildcard(conn):
    make_customer(conn, email="p@example.com", name="Plain Name")
    assert customers_service.search_customers(conn, "%") == []


def test_search_route(client, conn):
    hit = make_customer(conn, email="route@example.com", name="Findable Person")
    make_customer(conn, email="nope@example.com", name="Someone Else")
    response = client.get("/customers/search", params={"q": "findable"})
    assert response.status_code == 200
    assert [c["id"] for c in response.json()] == [hit["id"]]
    assert client.get("/customers/search", params={"q": " "}).json() == []
'''

SOLUTION = [
    after(
        CUSTOMERS_REPO,
        'conn.execute("UPDATE customers SET name = ? WHERE id = ?", (name, customer_id))\n',
        '''

def search_customers(conn: sqlite3.Connection, term: str) -> list[dict[str, Any]]:
    needle = term.lower()
    rows = conn.execute("SELECT * FROM customers ORDER BY name COLLATE NOCASE, id")
    return [dict(r) for r in rows if needle in r["name"].lower() or needle in r["email"].lower()]
''',
    ),
    after(
        CUSTOMERS_SERVICE,
        '''    return customers_repo.list_customers(conn)
''',
        '''

def search_customers(conn: sqlite3.Connection, term: str) -> list[dict[str, Any]]:
    if not term.strip():
        return []
    return customers_repo.search_customers(conn, term.strip())
''',
    ),
    before(
        CUSTOMERS_ROUTES,
        '@router.get("/{customer_id}")',
        '''@router.get("/search")
def search_customers(q: str, conn: Conn) -> list[dict[str, Any]]:
    return customers_service.search_customers(conn, q)


''',
    ),
    test_file(
        "customer_search",
        '''
from orderdesk.services import customers as customers_service
from tests.factories import make_customer


def test_search_by_name(conn):
    hit = make_customer(conn, name="Needle")
    make_customer(conn, name="Hay")
    assert [c["id"] for c in customers_service.search_customers(conn, "needl")] == [hit["id"]]
''',
    ),
]

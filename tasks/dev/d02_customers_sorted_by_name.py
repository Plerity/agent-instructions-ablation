from _helpers import CUSTOMERS_REPO, sub, test_file

REQUEST = """
`customers.list_customers(conn)` should return the customers sorted by name, ignoring upper and lower case. Customers
with the same name stay in id order.
"""

APPLIES = ("tests",)

TESTS = '''
from orderdesk.services import customers as customers_service
from tests.factories import make_customer


def test_sorted_by_name_ignoring_case(conn):
    make_customer(conn, name="bob")
    make_customer(conn, name="Alice")
    make_customer(conn, name="carol")
    assert [c["name"] for c in customers_service.list_customers(conn)] == ["Alice", "bob", "carol"]


def test_same_name_keeps_id_order(conn):
    first = make_customer(conn, name="Sam")
    second = make_customer(conn, name="sam")
    assert [c["id"] for c in customers_service.list_customers(conn)] == [first["id"], second["id"]]
'''

SOLUTION = [
    sub(CUSTOMERS_REPO, 'SELECT * FROM customers ORDER BY id', 'SELECT * FROM customers ORDER BY name COLLATE NOCASE, id'),
    test_file(
        "customers_sorting",
        '''
from orderdesk.services import customers as customers_service
from tests.factories import make_customer


def test_list_customers_is_sorted_by_name(conn):
    make_customer(conn, name="zed")
    make_customer(conn, name="Amy")
    assert [c["name"] for c in customers_service.list_customers(conn)] == ["Amy", "zed"]
''',
    ),
]

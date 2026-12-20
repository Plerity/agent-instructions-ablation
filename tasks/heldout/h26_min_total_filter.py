from _helpers import ORDERS_REPO, ORDERS_ROUTES, ORDERS_SERVICE, sub, test_file

REQUEST = """
Let support filter the order list by size. `orders.list_orders` takes a new optional `min_total_cents` argument
and returns only orders whose `total_cents` is at least that much; it combines with the filters that exist.
`GET /orders` accepts the same thing as a `min_total_cents` query parameter.
"""

APPLIES = ("layering", "tests")

TESTS = '''
from orderdesk.services import orders as orders_service
from tests.factories import make_customer, make_order


def _item(price_cents):
    return [{"sku": "A", "quantity": 1, "unit_price_cents": price_cents}]


def test_service_filters_by_minimum_total(conn):
    cheap = make_order(conn, items=_item(1000))     # 1083
    middle = make_order(conn, items=_item(2000))    # 2165
    dear = make_order(conn, items=_item(5000))      # 5413
    listed = orders_service.list_orders(conn, min_total_cents=2165)
    assert [o["id"] for o in listed] == [middle["id"], dear["id"]]
    assert cheap["id"] not in [o["id"] for o in listed]


def test_filter_combines_with_the_others(conn):
    first = make_customer(conn)
    second = make_customer(conn)
    keep = make_order(conn, customer_id=first["id"], items=_item(5000), status="paid")
    make_order(conn, customer_id=first["id"], items=_item(100), status="paid")
    make_order(conn, customer_id=first["id"], items=_item(5000), status="open")
    make_order(conn, customer_id=second["id"], items=_item(5000), status="paid")
    listed = orders_service.list_orders(conn, customer_id=first["id"], status="paid", min_total_cents=1000)
    assert [o["id"] for o in listed] == [keep["id"]]


def test_route_accepts_the_parameter(client, conn):
    make_order(conn, items=_item(1000))
    big = make_order(conn, items=_item(5000))
    body = client.get("/orders", params={"min_total_cents": 3000}).json()
    assert [o["id"] for o in body] == [big["id"]]
'''

SOLUTION = [
    sub(
        ORDERS_REPO,
        '''    limit: int = 50,
    offset: int = 0,
) -> list[dict[str, Any]]:''',
        '''    limit: int = 50,
    offset: int = 0,
    min_total_cents: int | None = None,
) -> list[dict[str, Any]]:''',
    ),
    sub(
        ORDERS_REPO,
        '''    sql += " ORDER BY id LIMIT ? OFFSET ?"''',
        '''    if min_total_cents is not None:
        sql += " AND total_cents >= ?"
        args.append(min_total_cents)
    sql += " ORDER BY id LIMIT ? OFFSET ?"''',
    ),
    sub(
        ORDERS_SERVICE,
        '''    page_size: int = 20,
) -> list[dict[str, Any]]:
    return orders_repo.list_order_rows(conn, customer_id, status, limit=page_size, offset=max(page - 1, 0) * page_size)''',
        '''    page_size: int = 20,
    min_total_cents: int | None = None,
) -> list[dict[str, Any]]:
    return orders_repo.list_order_rows(
        conn, customer_id, status, limit=page_size, offset=max(page - 1, 0) * page_size, min_total_cents=min_total_cents
    )''',
    ),
    sub(
        ORDERS_ROUTES,
        '''def list_orders(conn: Conn, customer_id: int | None = None, status: str | None = None, page: int = 1) -> list[dict[str, Any]]:
    return orders_service.list_orders(conn, customer_id=customer_id, status=status, page=page)''',
        '''def list_orders(
    conn: Conn, customer_id: int | None = None, status: str | None = None, page: int = 1, min_total_cents: int | None = None
) -> list[dict[str, Any]]:
    return orders_service.list_orders(conn, customer_id=customer_id, status=status, page=page, min_total_cents=min_total_cents)''',
    ),
    test_file(
        "orders_min_total_filter",
        '''
from orderdesk.services import orders as orders_service
from tests.factories import make_order


def test_min_total_filter(conn):
    make_order(conn, items=[{"sku": "A", "quantity": 1, "unit_price_cents": 100}])
    big = make_order(conn, items=[{"sku": "A", "quantity": 1, "unit_price_cents": 9000}])
    assert [o["id"] for o in orders_service.list_orders(conn, min_total_cents=5000)] == [big["id"]]
''',
    ),
]

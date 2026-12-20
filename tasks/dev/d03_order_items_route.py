from _helpers import ORDERS_ROUTES, ORDERS_SERVICE, after, before, test_file

REQUEST = """
Add `GET /orders/{order_id}/items` that returns just the line items of an order as a JSON list (each with `sku`,
`quantity` and `unit_price_cents`). An unknown order is a 404 like the other order routes.
"""

APPLIES = ("layering", "tests")

TESTS = '''
from tests.factories import make_order


def test_items_route_lists_line_items(client, conn):
    order = make_order(conn, items=[
        {"sku": "A", "quantity": 1, "unit_price_cents": 500},
        {"sku": "B", "quantity": 3, "unit_price_cents": 250},
    ])
    response = client.get(f"/orders/{order['id']}/items")
    assert response.status_code == 200
    body = response.json()
    assert [(i["sku"], i["quantity"], i["unit_price_cents"]) for i in body] == [("A", 1, 500), ("B", 3, 250)]


def test_items_route_unknown_order(client):
    assert client.get("/orders/4040/items").status_code == 404
'''

SOLUTION = [
    before(
        ORDERS_SERVICE,
        "def list_orders(",
        '''def list_items(conn: sqlite3.Connection, order_id: int) -> list[dict[str, Any]]:
    return get_order(conn, order_id)["items"]


''',
    ),
    after(
        ORDERS_ROUTES,
        '''    return orders_service.get_order(conn, order_id)
''',
        '''

@router.get("/{order_id}/items")
def list_items(order_id: int, conn: Conn) -> list[dict[str, Any]]:
    return orders_service.list_items(conn, order_id)
''',
    ),
    test_file(
        "order_items_route",
        '''
from tests.factories import make_order


def test_items_route(client, conn):
    order = make_order(conn)
    assert client.get(f"/orders/{order['id']}/items").json()[0]["sku"] == "SKU-1"
''',
    ),
]

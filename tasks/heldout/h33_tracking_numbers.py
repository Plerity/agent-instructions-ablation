from _helpers import ORDERS_REPO, ORDERS_ROUTES, ORDERS_SERVICE, after, before, migration, test_file

REQUEST = """
Record parcel tracking numbers on shipped orders. Add `orders.add_tracking(conn, order_id, carrier, tracking_number,
actor)`, which stores them and returns the entry as a dict with `carrier` and `tracking_number`, and
`orders.list_tracking(conn, order_id)`, which returns the order's entries oldest first. Only shipped orders can get
tracking (`OrderStateError` otherwise); blank carrier or tracking number raises `ValidationError`; an unknown order
raises `NotFound`. Expose them as `POST /orders/{order_id}/tracking` (JSON body with `carrier` and `tracking_number`,
answers 201 with the entry) and `GET /orders/{order_id}/tracking`.
"""

APPLIES = ("migration", "layering", "audit", "tests")

TESTS = '''
import pytest

from orderdesk.errors import NotFound, OrderStateError, ValidationError
from orderdesk.services import orders as orders_service
from tests.factories import make_order


def test_tracking_entries_come_back_oldest_first(conn):
    order = make_order(conn, status="shipped")
    first = orders_service.add_tracking(conn, order["id"], "UPS", "1Z999", "tests")
    assert first["carrier"] == "UPS" and first["tracking_number"] == "1Z999"
    orders_service.add_tracking(conn, order["id"], "FedEx", "7777", "tests")
    entries = orders_service.list_tracking(conn, order["id"])
    assert [(e["carrier"], e["tracking_number"]) for e in entries] == [("UPS", "1Z999"), ("FedEx", "7777")]


def test_only_shipped_orders(conn):
    order = make_order(conn, status="paid")
    with pytest.raises(OrderStateError):
        orders_service.add_tracking(conn, order["id"], "UPS", "1Z999", "tests")


def test_blank_values_and_unknown_order(conn):
    order = make_order(conn, status="shipped")
    with pytest.raises(ValidationError):
        orders_service.add_tracking(conn, order["id"], " ", "1Z999", "tests")
    with pytest.raises(ValidationError):
        orders_service.add_tracking(conn, order["id"], "UPS", "", "tests")
    with pytest.raises(NotFound):
        orders_service.add_tracking(conn, 999, "UPS", "1Z999", "tests")
    with pytest.raises(NotFound):
        orders_service.list_tracking(conn, 999)


def test_tracking_routes(client, conn):
    order = make_order(conn, status="shipped")
    created = client.post(f"/orders/{order['id']}/tracking", json={"carrier": "DHL", "tracking_number": "ABC123"})
    assert created.status_code == 201
    assert created.json()["tracking_number"] == "ABC123"
    listed = client.get(f"/orders/{order['id']}/tracking").json()
    assert [e["carrier"] for e in listed] == ["DHL"]
    unpaid = make_order(conn)
    assert client.post(f"/orders/{unpaid['id']}/tracking", json={"carrier": "DHL", "tracking_number": "X"}).status_code == 409
'''

SOLUTION = [
    migration(
        "0006_create_order_tracking",
        """CREATE TABLE order_tracking (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL REFERENCES orders (id),
    carrier TEXT NOT NULL,
    tracking_number TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);""",
        "DROP TABLE order_tracking;",
    ),
    before(
        ORDERS_REPO,
        "def update_status(",
        '''def insert_tracking(conn: sqlite3.Connection, order_id: int, carrier: str, tracking_number: str) -> int:
    cursor = conn.execute(
        "INSERT INTO order_tracking (order_id, carrier, tracking_number) VALUES (?, ?, ?)", (order_id, carrier, tracking_number)
    )
    return int(cursor.lastrowid)


def tracking_for_order(conn: sqlite3.Connection, order_id: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT id, carrier, tracking_number, created_at FROM order_tracking WHERE order_id = ? ORDER BY id", (order_id,)
    )
    return [dict(row) for row in rows]


''',
    ),
    before(
        ORDERS_SERVICE,
        "def estimate_shipping(",
        '''def add_tracking(conn: sqlite3.Connection, order_id: int, carrier: str, tracking_number: str, actor: str) -> dict[str, Any]:
    order = get_order(conn, order_id)
    if order["status"] != "shipped":
        raise OrderStateError("tracking can only be added to shipped orders")
    if not carrier.strip() or not tracking_number.strip():
        raise ValidationError("carrier and tracking number are required")
    with conn:
        entry_id = orders_repo.insert_tracking(conn, order_id, carrier.strip(), tracking_number.strip())
        audit.record(conn, actor, "order.tracking_added", "order", order_id, {"entry_id": entry_id})
    return next(e for e in orders_repo.tracking_for_order(conn, order_id) if e["id"] == entry_id)


def list_tracking(conn: sqlite3.Connection, order_id: int) -> list[dict[str, Any]]:
    get_order(conn, order_id)
    return orders_repo.tracking_for_order(conn, order_id)


''',
    ),
    after(
        ORDERS_ROUTES,
        '''    return {"shipping_cents": orders_service.estimate_shipping(conn, order_id)}
''',
        '''

class TrackingIn(BaseModel):
    carrier: str
    tracking_number: str


@router.post("/{order_id}/tracking", status_code=201)
def add_tracking(order_id: int, body: TrackingIn, conn: Conn, actor: Actor) -> dict[str, Any]:
    return orders_service.add_tracking(conn, order_id, body.carrier, body.tracking_number, actor)


@router.get("/{order_id}/tracking")
def list_tracking(order_id: int, conn: Conn) -> list[dict[str, Any]]:
    return orders_service.list_tracking(conn, order_id)
''',
    ),
    test_file(
        "order_tracking",
        '''
from orderdesk.services import orders as orders_service
from tests.factories import make_order


def test_add_tracking(conn):
    order = make_order(conn, status="shipped")
    orders_service.add_tracking(conn, order["id"], "UPS", "1Z", "tests")
    assert len(orders_service.list_tracking(conn, order["id"])) == 1
''',
    ),
]

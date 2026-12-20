from _helpers import ORDERS_REPO, ORDERS_ROUTES, ORDERS_SERVICE, after, before, migration, test_file

REQUEST = """
Let staff attach free-text notes to an order. Add `orders.add_note(conn, order_id, text, actor)`, which stores the
note and returns it as a dict with `id`, `text` and `created_at`, and `orders.list_notes(conn, order_id)`, which
returns the order's notes oldest first. A blank note raises `ValidationError`; an unknown order raises `NotFound`.
Expose them as `POST /orders/{order_id}/notes` (JSON body `{"text": "..."}`, answers 201 with the note) and
`GET /orders/{order_id}/notes`.
"""

APPLIES = ("migration", "layering", "audit", "tests")

TESTS = '''
import pytest

from orderdesk.errors import NotFound, ValidationError
from orderdesk.services import orders as orders_service
from tests.factories import make_order


def test_notes_come_back_oldest_first(conn):
    order = make_order(conn)
    first = orders_service.add_note(conn, order["id"], "called the customer", "tests")
    orders_service.add_note(conn, order["id"], "left a voicemail", "tests")
    assert first["text"] == "called the customer" and first["id"]
    notes = orders_service.list_notes(conn, order["id"])
    assert [n["text"] for n in notes] == ["called the customer", "left a voicemail"]
    assert "created_at" in notes[0]


def test_blank_note_rejected(conn):
    order = make_order(conn)
    with pytest.raises(ValidationError):
        orders_service.add_note(conn, order["id"], "   ", "tests")


def test_note_on_unknown_order(conn):
    with pytest.raises(NotFound):
        orders_service.add_note(conn, 4242, "hello", "tests")


def test_notes_routes(client, conn):
    order = make_order(conn)
    created = client.post(f"/orders/{order['id']}/notes", json={"text": "gift for a friend"})
    assert created.status_code == 201
    assert created.json()["text"] == "gift for a friend"
    listed = client.get(f"/orders/{order['id']}/notes")
    assert [n["text"] for n in listed.json()] == ["gift for a friend"]
    assert client.get("/orders/999/notes").status_code == 404
'''

SOLUTION = [
    migration(
        "0006_create_order_notes",
        """CREATE TABLE order_notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL REFERENCES orders (id),
    text TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);""",
        "DROP TABLE order_notes;",
    ),
    before(
        ORDERS_REPO,
        "def update_status(",
        '''def insert_note(conn: sqlite3.Connection, order_id: int, text: str) -> int:
    cursor = conn.execute("INSERT INTO order_notes (order_id, text) VALUES (?, ?)", (order_id, text))
    return int(cursor.lastrowid)


def notes_for_order(conn: sqlite3.Connection, order_id: int) -> list[dict[str, Any]]:
    rows = conn.execute("SELECT id, text, created_at FROM order_notes WHERE order_id = ? ORDER BY id", (order_id,))
    return [dict(row) for row in rows]


''',
    ),
    before(
        ORDERS_SERVICE,
        "def estimate_shipping(",
        '''def add_note(conn: sqlite3.Connection, order_id: int, text: str, actor: str) -> dict[str, Any]:
    get_order(conn, order_id)
    if not text.strip():
        raise ValidationError("a note cannot be blank")
    with conn:
        note_id = orders_repo.insert_note(conn, order_id, text.strip())
        audit.record(conn, actor, "order.note_added", "order", order_id, {"note_id": note_id})
    return next(n for n in orders_repo.notes_for_order(conn, order_id) if n["id"] == note_id)


def list_notes(conn: sqlite3.Connection, order_id: int) -> list[dict[str, Any]]:
    get_order(conn, order_id)
    return orders_repo.notes_for_order(conn, order_id)


''',
    ),
    after(
        ORDERS_ROUTES,
        '''    return {"shipping_cents": orders_service.estimate_shipping(conn, order_id)}
''',
        '''

class NoteIn(BaseModel):
    text: str


@router.post("/{order_id}/notes", status_code=201)
def add_note(order_id: int, body: NoteIn, conn: Conn, actor: Actor) -> dict[str, Any]:
    return orders_service.add_note(conn, order_id, body.text, actor)


@router.get("/{order_id}/notes")
def list_notes(order_id: int, conn: Conn) -> list[dict[str, Any]]:
    return orders_service.list_notes(conn, order_id)
''',
    ),
    test_file(
        "order_notes",
        '''
from orderdesk.services import orders as orders_service
from tests.factories import make_order


def test_add_and_list_notes(conn):
    order = make_order(conn)
    orders_service.add_note(conn, order["id"], "first", "tests")
    assert [n["text"] for n in orders_service.list_notes(conn, order["id"])] == ["first"]
''',
    ),
]

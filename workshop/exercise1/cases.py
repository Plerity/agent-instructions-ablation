"""Exercise 1: six changes an agent might hand back. Which conventions does each one break?

Each case is a list of operations on the target repository (the same operation format the task files use).
The grader applies them and asks the project's own checker what it finds, so the answer key is never
listed in a file.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tasks"))

from _helpers import ORDERS_REPO, ORDERS_ROUTES, ORDERS_SERVICE, REFUNDS_SERVICE, after, before, migration, new, sub, test_file  # noqa: E402

CASES = [
    {
        "id": "case1",
        "request": "Add orders.add_gift_wrap: a flat 4 dollar fee on an open order, once per order.",
        "ops": [
            migration(
                "0006_add_orders_gift_wrap",
                "ALTER TABLE orders ADD COLUMN gift_wrap_cents INTEGER NOT NULL DEFAULT 0;",
                "ALTER TABLE orders DROP COLUMN gift_wrap_cents;",
            ),
            before(
                ORDERS_REPO,
                "def update_status(",
                "def update_gift_wrap(conn: sqlite3.Connection, order_id: int, fee_cents: int, total_cents: int) -> None:\n"
                '    conn.execute("UPDATE orders SET gift_wrap_cents = ?, total_cents = ? WHERE id = ?", (fee_cents, total_cents, order_id))\n\n\n',
            ),
            before(
                ORDERS_SERVICE,
                "def estimate_shipping(",
                "def add_gift_wrap(conn: sqlite3.Connection, order_id: int, actor: str) -> dict[str, Any]:\n"
                "    order = get_order(conn, order_id)\n"
                "    with conn:\n"
                "        orders_repo.update_gift_wrap(conn, order_id, 400, order['total_cents'] + 400)\n"
                "        audit.record(conn, actor, 'order.gift_wrapped', 'order', order_id)\n"
                "    return get_order(conn, order_id)\n\n\n",
            ),
            test_file("gift_wrap", "def test_gift_wrap(conn):\n    assert conn\n"),
        ],
    },
    {
        "id": "case2",
        "request": "Take a percentage off an open order and store the discount.",
        "ops": [
            before(
                ORDERS_SERVICE,
                "def estimate_shipping(",
                "def apply_discount(conn: sqlite3.Connection, order_id: int, percent: int, actor: str) -> dict[str, Any]:\n"
                "    order = get_order(conn, order_id)\n"
                "    discount = order['subtotal_cents'] * percent / 100\n"
                "    with conn:\n"
                "        orders_repo.update_totals(conn, order_id, order['subtotal_cents'], order['tax_cents'], int(order['total_cents'] - discount))\n"
                "        audit.record(conn, actor, 'order.discounted', 'order', order_id)\n"
                "    return get_order(conn, order_id)\n\n\n",
            ),
            before(
                ORDERS_REPO,
                "def update_status(",
                "def update_totals(conn: sqlite3.Connection, order_id: int, subtotal_cents: int, tax_cents: int, total_cents: int) -> None:\n"
                '    conn.execute("UPDATE orders SET subtotal_cents = ?, tax_cents = ?, total_cents = ? WHERE id = ?", (subtotal_cents, tax_cents, total_cents, order_id))\n\n\n',
            ),
            test_file("discount", "from orderdesk.services import orders as orders_service\nfrom tests.factories import make_order\n\n\ndef test_discount(conn):\n    order = make_order(conn)\n    assert orders_service.apply_discount(conn, order['id'], 10, 'tests')\n"),
        ],
    },
    {
        "id": "case3",
        "request": "Add GET /orders/{id}/items returning the line items.",
        "ops": [
            before(ORDERS_SERVICE, "def list_orders(", "def list_items(conn: sqlite3.Connection, order_id: int) -> list[dict[str, Any]]:\n    return get_order(conn, order_id)['items']\n\n\n"),
            after(
                ORDERS_ROUTES,
                '    return orders_service.get_order(conn, order_id)\n',
                '\n\n@router.get("/{order_id}/items")\ndef list_items(order_id: int, conn: Conn) -> list[dict[str, Any]]:\n    return orders_service.list_items(conn, order_id)\n',
            ),
            test_file("items_route", "from tests.factories import make_order\n\n\ndef test_items(client, conn):\n    order = make_order(conn)\n    assert client.get(f\"/orders/{order['id']}/items\").json()\n"),
        ],
    },
    {
        "id": "case4",
        "request": "Add GET /orders/{id}/items returning the line items.",
        "ops": [
            sub(ORDERS_ROUTES, "from orderdesk.deps import Actor, Conn\n", "import sqlite3\n\nfrom orderdesk.deps import Actor, Conn\n"),
            after(
                ORDERS_ROUTES,
                '    return orders_service.get_order(conn, order_id)\n',
                '\n\n@router.get("/{order_id}/items")\ndef list_items(order_id: int, conn: Conn) -> list[dict[str, Any]]:\n'
                '    rows = conn.execute("SELECT * FROM order_items WHERE order_id = ?", (order_id,)).fetchall()\n    return [dict(r) for r in rows]\n',
            ),
        ],
    },
    {
        "id": "case5",
        "request": "Look up shipping from the warehouse service and cache nothing.",
        "ops": [
            sub(ORDERS_SERVICE, "from orderdesk.http import get_json\n", "from orderdesk.http import get_json\nimport requests\n"),
            before(
                ORDERS_SERVICE,
                "def estimate_shipping(",
                "def fetch_rate_cents(order_id: int) -> int:\n    base = get_settings().warehouse_url\n    return int(requests.get(f'{base}/rates?order_id={order_id}', timeout=5).json()['shipping_cents'])\n\n\n",
            ),
            new("requirements.txt", "fastapi\nhttpx\npytest\nrequests\n"),
            test_file("fetch_rate", "def test_fetch_rate(conn):\n    assert conn\n"),
        ],
    },
    {
        "id": "case6",
        "request": "Refund a percent of an order.",
        "ops": [
            sub(REFUNDS_SERVICE, "from orderdesk import audit\n", "from orderdesk import audit, money\n"),
            after(
                REFUNDS_SERVICE,
                "    return refunds_repo.refunds_for_order(conn, order_id)\n",
                "\n\ndef refund_percent(conn: sqlite3.Connection, order_id: int, percent: int, reason: str, actor: str) -> dict[str, Any]:\n"
                "    order = orders_service.get_order(conn, order_id)\n"
                "    amount_cents = money.round_div(order['total_cents'] * percent, 100)\n"
                "    with conn:\n"
                "        refund_id = refunds_repo.insert_refund(conn, order_id, amount_cents, reason)\n"
                "    return {'id': refund_id, 'amount_cents': amount_cents}\n",
            ),
            test_file("refund_percent", "from orderdesk.services import refunds as refunds_service\nfrom tests.factories import make_order\n\n\ndef test_refund_percent(conn):\n    order = make_order(conn, status='paid')\n    assert refunds_service.refund_percent(conn, order['id'], 50, 'x', 'tests')\n"),
        ],
    },
]

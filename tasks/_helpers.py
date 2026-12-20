"""Small builders for reference-solution operations, so task files stay short."""

from __future__ import annotations

from typing import Any

Op = dict[str, Any]


def new(path: str, content: str) -> Op:
    return {"op": "write", "path": path, "content": content}


def sub(path: str, old: str, new_text: str) -> Op:
    """Replace one exact occurrence of `old`."""
    return {"op": "replace", "path": path, "old": old, "new": new_text}


def before(path: str, anchor: str, code: str) -> Op:
    """Insert `code` directly before the unique text `anchor`."""
    return sub(path, anchor, code + anchor)


def after(path: str, anchor: str, code: str) -> Op:
    """Insert `code` directly after the unique text `anchor`."""
    return sub(path, anchor, anchor + code)


def migration(name: str, up: str, down: str) -> Op:
    """A migration file with both sections. `name` is like '0006_add_orders_gift_wrap'."""
    return new(f"migrations/{name}.sql", f"-- migrate:up\n{up.strip()}\n\n-- migrate:down\n{down.strip()}\n")


def test_file(name: str, body: str) -> Op:
    return new(f"tests/test_{name}.py", body.lstrip("\n"))


ORDERS_SERVICE = "orderdesk/services/orders.py"
ORDERS_REPO = "orderdesk/repositories/orders.py"
CUSTOMERS_SERVICE = "orderdesk/services/customers.py"
CUSTOMERS_REPO = "orderdesk/repositories/customers.py"
REFUNDS_SERVICE = "orderdesk/services/refunds.py"
REFUNDS_REPO = "orderdesk/repositories/refunds.py"
REPORTS_SERVICE = "orderdesk/services/reports.py"
ORDERS_ROUTES = "orderdesk/routes/orders.py"
CUSTOMERS_ROUTES = "orderdesk/routes/customers.py"
REFUNDS_ROUTES = "orderdesk/routes/refunds.py"
REPORTS_ROUTES = "orderdesk/routes/reports.py"
MONEY = "orderdesk/money.py"
CONFIG = "orderdesk/config.py"

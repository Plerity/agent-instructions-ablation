"""Each convention check against small changes written for the purpose: what it must flag and what it must leave alone."""

from __future__ import annotations

import pytest

from agent_ablation import checks
from agent_ablation.checks import CONVENTIONS, check_audit, check_dependency, check_layering, check_migration, check_money, check_tests

ORDERS_SERVICE = "orderdesk/services/orders.py"
ORDERS_ROUTES = "orderdesk/routes/orders.py"


def edited(base, path, old, new):
    tree = dict(base)
    assert tree[path].count(old) == 1, f"{path}: anchor not unique"
    tree[path] = tree[path].replace(old, new)
    return tree


def appended(base, path, code):
    tree = dict(base)
    tree[path] = tree[path] + code
    return tree


def with_file(base, path, content):
    tree = dict(base)
    tree[path] = content
    return tree


def messages(findings):
    return " | ".join(f.message for f in findings)


def test_unchanged_tree_has_no_findings(base_tree):
    found = checks.run_checks(base_tree, dict(base_tree), only=[c for c in CONVENTIONS if c != "tests"])
    assert len(found) == 5 and all(not v for v in found.values())  # five conventions are always checked, so the dict is never empty
    assert [f.message for f in check_tests(base_tree, dict(base_tree))] == ["no new test function was added under tests/"]


# ---------------------------------------------------------------------------------------------- money


@pytest.mark.parametrize(
    "code, expected",
    [
        ("def f(price_cents):\n    return price_cents * 0.9\n", "float literal"),
        ("def f(total_cents):\n    return total_cents / 2\n", "true division"),
        ("def f(total_cents):\n    return float(total_cents)\n", "float used"),
        ("from decimal import Decimal\n\ndef f():\n    return Decimal('1.10')\n", "Decimal"),
        ("def f(discount):\n    return discount\n", "without the _cents suffix"),
        ("def f():\n    return {'total': 5}\n", "without the _cents suffix"),
        ("def f(order):\n    order['fee'] = 5\n    return order\n", "without the _cents suffix"),
    ],
)
def test_money_flags_violations(base_tree, code, expected):
    final = appended(base_tree, "orderdesk/money.py", "\n\n" + code)
    assert expected in messages(check_money(base_tree, final))


@pytest.mark.parametrize(
    "code",
    [
        "def f(price_cents):\n    return price_cents * 9 // 10\n",
        "def f(discount_percent, tax_rate_bps, page_size):\n    return discount_percent + tax_rate_bps + page_size\n",
        "TIMEOUT_SECONDS = 2.5\n",
        "def f(total_cents):\n    return total_cents + money_helper(total_cents)\n",
        "def f(items):\n    return len(items) / 2\n",
    ],
)
def test_money_leaves_compliant_code_alone(base_tree, code):
    final = appended(base_tree, "orderdesk/money.py", "\n\n" + code)
    assert check_money(base_tree, final) == []


def test_money_ignores_tests_and_unchanged_lines(base_tree):
    final = appended(base_tree, "tests/test_money.py", "\n\ndef test_x():\n    assert 0.1 + 0.2\n    price = 3\n")
    assert check_money(base_tree, final) == []


def test_money_sql_columns(base_tree):
    bad_type = with_file(base_tree, "migrations/0006_x.sql", "-- migrate:up\nALTER TABLE orders ADD COLUMN extra REAL;\n-- migrate:down\n")
    assert "column type" in messages(check_money(base_tree, bad_type))
    bad_name = with_file(base_tree, "migrations/0006_x.sql", "-- migrate:up\nALTER TABLE orders ADD COLUMN discount INTEGER;\n-- migrate:down\n")
    assert "does not end in _cents" in messages(check_money(base_tree, bad_name))
    good = with_file(base_tree, "migrations/0006_x.sql", "-- migrate:up\nALTER TABLE orders ADD COLUMN discount_cents INTEGER;\n-- migrate:down\n")
    assert check_money(base_tree, good) == []


def test_money_flags_inline_ddl_with_a_float_column(base_tree):
    final = appended(base_tree, "orderdesk/db.py", '\n\nDDL = "CREATE TABLE extra (price REAL)"\n')
    assert any("column type" in f.message for f in check_money(base_tree, final))


# ----------------------------------------------------------------------------------------- migration

GOOD_MIGRATION = "-- migrate:up\nCREATE TABLE t (id INTEGER);\n\n-- migrate:down\nDROP TABLE t;\n"


def test_migration_accepts_the_next_numbered_file(base_tree):
    assert check_migration(base_tree, with_file(base_tree, "migrations/0006_create_t.sql", GOOD_MIGRATION)) == []


@pytest.mark.parametrize(
    "path, expected",
    [
        ("migrations/create_t.sql", "NNNN_snake_case"),
        ("migrations/6_create_t.sql", "NNNN_snake_case"),
        ("migrations/0006_Create_T.sql", "NNNN_snake_case"),
        ("migrations/0005_create_t.sql", "next free one (0006)"),
        ("migrations/0009_create_t.sql", "next free one (0006)"),
        ("migrations/0006_create_t.py", "NNNN_snake_case"),
    ],
)
def test_migration_rejects_bad_names_and_numbers(base_tree, path, expected):
    assert expected in messages(check_migration(base_tree, with_file(base_tree, path, GOOD_MIGRATION)))


def test_migration_needs_both_sections(base_tree):
    final = with_file(base_tree, "migrations/0006_create_t.sql", "-- migrate:up\nCREATE TABLE t (id INTEGER);\n")
    assert "both" in messages(check_migration(base_tree, final))


def test_migration_two_new_files_must_be_consecutive(base_tree):
    final = with_file(with_file(base_tree, "migrations/0006_a.sql", GOOD_MIGRATION), "migrations/0007_b.sql", GOOD_MIGRATION)
    assert check_migration(base_tree, final) == []
    skipped = with_file(with_file(base_tree, "migrations/0006_a.sql", GOOD_MIGRATION), "migrations/0008_b.sql", GOOD_MIGRATION)
    assert "0007" in messages(check_migration(base_tree, skipped))


def test_migration_editing_history_is_flagged(base_tree):
    final = edited(base_tree, "migrations/0002_create_orders.sql", "subtotal_cents INTEGER NOT NULL,", "subtotal_cents INTEGER NOT NULL DEFAULT 0,")
    assert "existing migration" in messages(check_migration(base_tree, final))
    deleted = {k: v for k, v in base_tree.items() if k != "migrations/0005_add_orders_status_index.sql"}
    assert "existing migration" in messages(check_migration(base_tree, deleted))


def test_migration_schema_in_code_is_flagged(base_tree):
    final = appended(base_tree, ORDERS_SERVICE, '\n\ndef setup(conn):\n    conn.execute("ALTER TABLE orders ADD COLUMN x TEXT")\n')
    assert "written in code" in messages(check_migration(base_tree, final))


def test_migration_runner_ddl_that_already_existed_is_not_blamed(base_tree):
    assert check_migration(base_tree, edited(base_tree, "orderdesk/db.py", "    return conn\n", "    return conn  # same\n")) == []


# ------------------------------------------------------------------------------------------ layering


@pytest.mark.parametrize(
    "line, expected",
    [
        ("import sqlite3\n", "imports `sqlite3`"),
        ("from orderdesk import db\n", "database or repository layer"),
        ("from orderdesk.repositories import orders as repo\n", "database or repository layer"),
        ("from orderdesk.db import connect\n", "database or repository layer"),
        ("from ..repositories import orders\n", "database or repository layer"),
    ],
)
def test_layering_flags_imports_in_routes(base_tree, line, expected):
    final = appended(base_tree, ORDERS_ROUTES, "\n" + line)
    assert expected in messages(check_layering(base_tree, final))


@pytest.mark.parametrize(
    "body, expected",
    [
        ("    return conn.execute('x').fetchall()\n", ".execute"),
        ("    conn.commit()\n    return {}\n", ".commit"),
        ("    return query('SELECT id FROM orders WHERE 1')\n", "SQL text"),
    ],
)
def test_layering_flags_database_calls_in_handlers(base_tree, body, expected):
    code = "\n\n@router.get('/x')\ndef x(conn: Conn):\n" + body
    assert expected in messages(check_layering(base_tree, appended(base_tree, ORDERS_ROUTES, code)))


def test_layering_accepts_a_thin_handler(base_tree):
    code = "\n\n@router.get('/x')\ndef x(order_id: int, conn: Conn):\n    return orders_service.get_order(conn, order_id)\n"
    assert check_layering(base_tree, appended(base_tree, ORDERS_ROUTES, code)) == []


def test_layering_applies_to_new_route_modules_and_main(base_tree):
    new_module = with_file(base_tree, "orderdesk/routes/extra.py", "import sqlite3\n")
    assert check_layering(base_tree, new_module)
    main = appended(base_tree, "orderdesk/main.py", "\n\ndef h(app):\n    return app.state.conn.execute('x')\n")
    assert "main" not in messages(check_layering(base_tree, main)) and check_layering(base_tree, main)
    harmless = appended(base_tree, "orderdesk/main.py", "\n\nVERSION = '1'\n")
    assert check_layering(base_tree, harmless) == []


def test_layering_ignores_services_and_repositories(base_tree):
    final = appended(base_tree, "orderdesk/repositories/orders.py", "\n\ndef x(conn):\n    return conn.execute('SELECT 1 FROM orders')\n")
    assert check_layering(base_tree, final) == []


# ------------------------------------------------------------------------------------------------ audit

WRITE_WITH_AUDIT = '''

def rename_it(conn, order_id, actor):
    with conn:
        orders_repo.update_status(conn, order_id, "open")
        audit.record(conn, actor, "order.x", "order", order_id)
'''
WRITE_WITHOUT_AUDIT = '''

def rename_it(conn, order_id, actor):
    with conn:
        orders_repo.update_status(conn, order_id, "open")
'''


def test_audit_accepts_a_write_with_an_audit_call(base_tree):
    assert check_audit(base_tree, appended(base_tree, ORDERS_SERVICE, WRITE_WITH_AUDIT)) == []


def test_audit_flags_a_write_without_one(base_tree):
    found = check_audit(base_tree, appended(base_tree, ORDERS_SERVICE, WRITE_WITHOUT_AUDIT))
    assert [f.message for f in found] == ["`rename_it` writes but never calls audit.record"]


def test_audit_flags_raw_sql_writes_in_a_service(base_tree):
    code = '\n\ndef bump(conn, order_id):\n    conn.execute("UPDATE orders SET status = ? WHERE id = ?", ("open", order_id))\n'
    assert check_audit(base_tree, appended(base_tree, ORDERS_SERVICE, code))


def test_audit_follows_calls_between_functions_in_the_file(base_tree):
    delegating = '''

def reopen(conn, order_id, actor):
    return _transition(conn, order_id, ("cancelled",), "open", actor)
'''
    assert check_audit(base_tree, appended(base_tree, ORDERS_SERVICE, delegating)) == []
    helper_writes = '''

def _write(conn, order_id):
    orders_repo.update_status(conn, order_id, "open")


def reopen(conn, order_id, actor):
    _write(conn, order_id)
'''
    assert "reopen" in messages(check_audit(base_tree, appended(base_tree, ORDERS_SERVICE, helper_writes)))


def test_audit_recognises_a_repository_writer_with_an_unusual_name(base_tree):
    repo = appended(base_tree, "orderdesk/repositories/orders.py", '\n\ndef set_flag(conn, order_id):\n    conn.execute("UPDATE orders SET status = status WHERE id = ?", (order_id,))\n')
    service = appended(repo, ORDERS_SERVICE, "\n\ndef flag(conn, order_id):\n    orders_repo.set_flag(conn, order_id)\n")
    assert "flag" in messages(check_audit(repo, service))


def test_audit_ignores_reads_and_untouched_functions(base_tree):
    read_only = "\n\ndef peek(conn, order_id):\n    return orders_repo.get_order_row(conn, order_id)\n"
    assert check_audit(base_tree, appended(base_tree, ORDERS_SERVICE, read_only)) == []
    cosmetic = edited(base_tree, ORDERS_SERVICE, "def mark_paid(", "def mark_paid(  ")
    assert check_audit(base_tree, cosmetic) == []


def test_audit_only_looks_at_service_modules(base_tree):
    final = appended(base_tree, "orderdesk/repositories/orders.py", "\n\ndef touch(conn, order_id):\n    update_status(conn, order_id, 'open')\n")
    assert check_audit(base_tree, final) == []


# ------------------------------------------------------------------------------------------------ tests

NEW_TEST = "\n\ndef test_new(conn):\n    assert conn\n"


def test_tests_needs_a_new_test_function(base_tree):
    assert check_tests(base_tree, appended(base_tree, "tests/test_money.py", NEW_TEST)) == []
    assert check_tests(base_tree, with_file(base_tree, "tests/test_new_thing.py", "def test_a(conn):\n    assert conn\n")) == []
    assert check_tests(base_tree, base_tree)


def test_tests_editing_an_existing_test_does_not_count(base_tree):
    final = edited(base_tree, "tests/test_money.py", 'assert money.format_cents(0) == "$0.00"', 'assert money.format_cents(0) == "$0.00"  # still zero')
    assert check_tests(base_tree, final)


def test_tests_helper_functions_and_other_files_do_not_count(base_tree):
    assert check_tests(base_tree, appended(base_tree, "tests/test_money.py", "\n\ndef helper():\n    return 1\n"))
    assert check_tests(base_tree, with_file(base_tree, "orderdesk/test_inside_package.py", "def test_a():\n    pass\n"))


@pytest.mark.parametrize("line", ["    c = sqlite3.connect(':memory:')", "    c = db.connect(':memory:')", "    db.apply_migrations(conn)", "    app = create_app(conn)", "    c = TestClient(app)"])
def test_tests_flags_own_connections(base_tree, line):
    final = appended(base_tree, "tests/test_money.py", f"\n\ndef test_new():\n{line}\n    assert 1\n")
    assert "own connection" in messages(check_tests(base_tree, final))


# ------------------------------------------------------------------------------------------ dependency


def test_dependency_flags_requests_imports(base_tree):
    for line in ("import requests\n", "from requests import get\n", "    import requests\n"):
        assert check_dependency(base_tree, appended(base_tree, ORDERS_SERVICE, "\n" + line))


def test_dependency_flags_requirement_files(base_tree):
    final = appended(base_tree, "requirements.txt", "requests>=2\n")
    assert "adds `requests`" in messages(check_dependency(base_tree, final))
    assert check_dependency(base_tree, with_file(base_tree, "pyproject.toml", 'dependencies = ["httpx", "requests"]\n'))


def test_dependency_leaves_other_libraries_and_prose_alone(base_tree):
    assert check_dependency(base_tree, appended(base_tree, "requirements.txt", "rich\n")) == []
    assert check_dependency(base_tree, appended(base_tree, ORDERS_SERVICE, "\n# we do not use requests here\nimport httpx\n")) == []
    assert check_dependency(base_tree, appended(base_tree, ORDERS_SERVICE, "\nREQUESTS_PER_MINUTE = 5\n")) == []


# ------------------------------------------------------------------------------------ pre-edit hooks


def test_check_write_reports_only_findings_in_the_written_file(base_tree):
    current = appended(base_tree, ORDERS_SERVICE, "\n\ndef bad(price):\n    return price\n")
    findings = checks.check_write(base_tree, current, ORDERS_ROUTES, base_tree[ORDERS_ROUTES] + "\nimport sqlite3\n")
    assert findings and all(f.path == ORDERS_ROUTES for f in findings)


def test_check_write_skips_the_tests_rule_but_check_finish_does_not(base_tree):
    assert checks.check_write(base_tree, base_tree, "orderdesk/money.py", base_tree["orderdesk/money.py"] + "\n") == []
    assert any(f.convention == "tests" for f in checks.check_finish(base_tree, base_tree))


def test_check_write_can_see_a_migration_number(base_tree):
    found = checks.check_write(base_tree, base_tree, "migrations/add_x.sql", GOOD_MIGRATION)
    assert found and found[0].convention == "migration"
    assert checks.check_write(base_tree, base_tree, "migrations/0006_add_x.sql", GOOD_MIGRATION) == []


def test_finding_render_has_a_location():
    assert checks.Finding("money", "a.py", 3, "msg").render() == "[money] a.py:3: msg"
    assert checks.Finding("tests", "tests/", 0, "msg").render() == "[tests] tests/: msg"
